"""`FileCredentialStore`: the on-disk `CredentialStore` (spec §3.2, C6).

The JSON is keyed `{org_id: {provider: {environment, fields, last_test}}}`.
Writes go to a temp file in the same directory, `fsync`, then
`os.replace` (atomic on POSIX), under a `threading.Lock` so concurrent
requests in this process never interleave a read-modify-write. The file
is created `0o600` and its (new) parent directory `0o700`; an existing
file found group- or other-readable at start-up is tightened to `0o600`
with a logged warning (never logging its contents). Corrupt JSON raises
`CredentialStoreError` at load time rather than being silently replaced
-- a bad file must never be "fixed" by throwing away someone's secrets.

`secret_fields` isn't part of the on-disk shape (it's derived, not
stored state); it's looked up from the static `PROVIDERS` / `FAKE_PROVIDER`
registry so a `StoredCredential` read back from disk still masks its
secret in `repr`/`str` the same as a freshly built one.
"""

import json
import logging
import os
import stat
import tempfile
import threading
from pathlib import Path

from . import http as quote_http
from .types import FAKE_PROVIDER, PROVIDERS, LastTest, StoredCredential

logger = logging.getLogger("palletopt_api.quotes")

_WORLD_OR_GROUP_BITS = 0o077


class CredentialStoreError(Exception):
    """The credential file exists but can't be parsed. Never raised to
    paper over a bad file by overwriting it -- the caller must fix or
    remove it by hand."""


def _secret_fields_for(provider: str) -> frozenset[str]:
    info = PROVIDERS.get(provider)
    if info is None and provider == FAKE_PROVIDER.name:
        info = FAKE_PROVIDER
    return info.secret_fields if info is not None else frozenset()


def _stored_creds_for_org(org: dict) -> list[StoredCredential]:
    """Every provider's `StoredCredential` currently on file for `org`
    (R25 defence in depth: `record_test` scrubs a message against ALL
    of these, not just the provider it's being recorded for)."""
    creds = []
    for provider, entry in org.items():
        fields = entry.get("fields") or {}
        if not fields:
            continue
        creds.append(
            StoredCredential(
                provider=provider,
                environment=entry.get("environment") or "test",
                fields=dict(fields),
                secret_fields=_secret_fields_for(provider),
            )
        )
    return creds


def _scrub_against_org_secrets(text: str, org: dict) -> str:
    scrubbed = text
    for cred in _stored_creds_for_org(org):
        scrubbed = quote_http.redact_secrets(scrubbed, cred)
    return scrubbed


class FileCredentialStore:
    """Implements `quotes.types.CredentialStore` over a local JSON file."""

    def __init__(self, path: str | os.PathLike) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        self._ensure_dir_and_file()
        # Validate the file parses at construction time (don't wait for
        # the first request to discover it's corrupt).
        self._load()

    # -- on-disk shape -----------------------------------------------------

    def _ensure_dir_and_file(self) -> None:
        parent = self._path.parent
        parent_is_new = not parent.exists()
        parent.mkdir(parents=True, exist_ok=True)
        if parent_is_new:
            os.chmod(parent, 0o700)
        # R17 (A-I2): an existing directory -- whatever its permissions --
        # is never chmod'd and nothing is logged about it. This app didn't
        # create it, may not own it, and a shared/operator-managed
        # directory's mode is not ours to silently tighten (or, worse,
        # fail startup over if we don't even own it).

        if not self._path.exists():
            self._atomic_write({})
            return

        if self._path.is_symlink():
            # Security review M1: never chmod through a symlink (it would
            # change an unrelated target's mode). The first atomic write
            # replaces the link with a real 0600 file anyway.
            logger.warning("credentials path %s is a symlink; not changing its target's mode", self._path)
            return

        mode = stat.S_IMODE(self._path.stat().st_mode)
        if mode & _WORLD_OR_GROUP_BITS:
            os.chmod(self._path, 0o600)
            logger.warning("credentials file %s was group/other-readable; fixed to 0600", self._path)

    def _load(self) -> dict:
        try:
            raw = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CredentialStoreError(f"credentials file {self._path} is not valid JSON: {exc}") from None
        if not isinstance(data, dict):
            raise CredentialStoreError(f"credentials file {self._path} must hold a JSON object")
        return data

    def _atomic_write(self, data: dict) -> None:
        parent = self._path.parent
        fd, tmp_name = tempfile.mkstemp(dir=parent, prefix=".credentials-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, self._path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    # -- CredentialStore protocol -------------------------------------------

    def get(self, org_id: str, provider: str) -> StoredCredential | None:
        with self._lock:
            data = self._load()
        entry = data.get(org_id, {}).get(provider)
        if entry is None:
            return None
        return StoredCredential(
            provider=provider,
            environment=entry["environment"],
            fields=dict(entry.get("fields", {})),
            secret_fields=_secret_fields_for(provider),
        )

    def put(self, org_id: str, provider: str, cred: StoredCredential) -> None:
        with self._lock:
            data = self._load()
            org = data.setdefault(org_id, {})
            existing = org.get(provider, {})
            org[provider] = {
                "environment": cred.environment,
                "fields": dict(cred.fields),
                "last_test": existing.get("last_test"),
            }
            self._atomic_write(data)

    def delete(self, org_id: str, provider: str) -> None:
        with self._lock:
            data = self._load()
            org = data.get(org_id)
            if org and provider in org:
                del org[provider]
                self._atomic_write(data)

    def list(self, org_id: str) -> list[StoredCredential]:
        with self._lock:
            data = self._load()
        org = data.get(org_id, {})
        return [
            StoredCredential(
                provider=provider,
                environment=entry["environment"],
                fields=dict(entry.get("fields", {})),
                secret_fields=_secret_fields_for(provider),
            )
            for provider, entry in org.items()
        ]

    def record_test(self, org_id: str, provider: str, result: LastTest) -> None:
        with self._lock:
            data = self._load()
            org = data.setdefault(org_id, {})
            entry = org.setdefault(provider, {"environment": None, "fields": {}, "last_test": None})
            # R25 defence in depth: scrub against every secret currently
            # stored for this org (not just this provider's), even
            # though every adapter is already expected to have scrubbed
            # its own message before raising -- this is the backstop if
            # one of them is ever wrong.
            scrubbed_message = _scrub_against_org_secrets(result.message, org)
            entry["last_test"] = {"ok": result.ok, "at": result.at, "message": scrubbed_message}
            self._atomic_write(data)

    def last_test(self, org_id: str, provider: str) -> LastTest | None:
        with self._lock:
            data = self._load()
        entry = data.get(org_id, {}).get(provider)
        if not entry or not entry.get("last_test"):
            return None
        raw = entry["last_test"]
        return LastTest(ok=raw["ok"], at=raw["at"], message=raw["message"])
