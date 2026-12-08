"""`FileCredentialStore` (Phase 6 task 4; spec §3.2, C6).

Perms, atomic writes, corruption handling and secret masking. Routes
are covered separately in `test_carriers_api.py`.
"""

import json
import logging
import os
import stat
import uuid

import pytest
from palletopt_api.quotes.credentials import CredentialStoreError, FileCredentialStore
from palletopt_api.quotes.types import LastTest, StoredCredential


def _mode(path) -> int:
    return stat.S_IMODE(os.stat(path).st_mode)


def test_creates_parent_dir_0700_and_file_0600(tmp_path):
    path = tmp_path / "nested" / "credentials.json"
    FileCredentialStore(path)
    assert path.exists()
    assert _mode(path) == 0o600
    assert _mode(path.parent) == 0o700


def test_existing_world_readable_file_is_fixed_with_warning(tmp_path, caplog):
    path = tmp_path / "credentials.json"
    path.write_text(json.dumps({"local": {}}), encoding="utf-8")
    os.chmod(path, 0o644)
    assert _mode(path) == 0o644

    with caplog.at_level(logging.WARNING, logger="palletopt_api.quotes"):
        FileCredentialStore(path)

    assert _mode(path) == 0o600
    assert any("fixed to 0600" in r.message for r in caplog.records)


def test_existing_dir_permissions_are_left_alone(tmp_path, caplog):
    """R17 (A-I2): an existing parent directory is never chmod'd, no
    matter its mode, and nothing is logged about it -- only a directory
    this store itself creates gets tightened to 0700."""
    path = tmp_path / "credentials.json"
    path.write_text(json.dumps({}), encoding="utf-8")
    os.chmod(path, 0o600)
    os.chmod(tmp_path, 0o755)

    with caplog.at_level(logging.WARNING, logger="palletopt_api.quotes"):
        FileCredentialStore(path)

    assert _mode(tmp_path) == 0o755  # untouched
    assert not any("0700" in r.message for r in caplog.records)
    # The file itself is still always tightened to 0600.
    assert _mode(path) == 0o600


def test_existing_dir_permission_error_on_chmod_never_blocks_the_store(tmp_path, monkeypatch):
    """R17 repro (review I2): pointing credentials at a file inside an
    existing, non-owned directory must never raise `PermissionError` at
    startup -- that only happened because the old code chmod'd ANY
    existing parent with group/other bits set. The fix never calls
    `os.chmod` on an existing directory at all, so even a directory
    where chmod would raise is never touched."""
    path = tmp_path / "credentials.json"
    real_chmod = os.chmod

    def _boom(target, mode, *a, **k):
        if os.fspath(target) == os.fspath(tmp_path):
            raise PermissionError(f"simulated: cannot chmod {target}")
        return real_chmod(target, mode, *a, **k)

    monkeypatch.setattr(os, "chmod", _boom)
    # tmp_path already exists (pytest created it) -- this is the "existing,
    # not-ours, possibly-shared directory" case from the review's repro.
    store = FileCredentialStore(path)
    assert store.get("local", "anything") is None


def test_atomic_write_survives_a_crash_before_replace(tmp_path, monkeypatch):
    path = tmp_path / "credentials.json"
    store = FileCredentialStore(path)
    store.put(
        "local",
        "easypost",
        StoredCredential(provider="easypost", environment="test", fields={"api_key": "before"}),
    )
    original = path.read_bytes()

    def _boom(*a, **k):
        raise OSError("simulated crash between temp write and replace")

    monkeypatch.setattr(os, "replace", _boom)
    with pytest.raises(OSError):
        store.put(
            "local",
            "easypost",
            StoredCredential(provider="easypost", environment="test", fields={"api_key": "after"}),
        )
    monkeypatch.undo()

    # The original file is untouched, and no stray temp file was left behind.
    assert path.read_bytes() == original
    assert store.get("local", "easypost").fields == {"api_key": "before"}
    leftovers = [p for p in tmp_path.iterdir() if p.name.startswith(".credentials-")]
    assert leftovers == []


def test_corrupt_json_raises_and_does_not_wipe_the_file(tmp_path):
    path = tmp_path / "credentials.json"
    path.write_text("{not valid json", encoding="utf-8")
    os.chmod(path, 0o600)

    with pytest.raises(CredentialStoreError):
        FileCredentialStore(path)

    # Unchanged -- a corrupt file is never "repaired" by overwriting it.
    assert path.read_text(encoding="utf-8") == "{not valid json"


def test_put_get_delete_roundtrip(tmp_path):
    store = FileCredentialStore(tmp_path / "credentials.json")
    assert store.get("local", "easypost") is None

    cred = StoredCredential(
        provider="easypost",
        environment="test",
        fields={"api_key": "EZTK_fake_0000"},
        secret_fields=frozenset({"api_key"}),
    )
    store.put("local", "easypost", cred)
    got = store.get("local", "easypost")
    assert got.environment == "test"
    assert got.fields == {"api_key": "EZTK_fake_0000"}

    assert [c.provider for c in store.list("local")] == ["easypost"]
    assert store.list("other") == []

    store.delete("local", "easypost")
    assert store.get("local", "easypost") is None
    # Idempotent.
    store.delete("local", "easypost")


def test_put_preserves_last_test_record_test_and_last_test(tmp_path):
    store = FileCredentialStore(tmp_path / "credentials.json")
    cred = StoredCredential(provider="usps", environment="test", fields={"client_id": "c1"})
    store.put("local", "usps", cred)
    assert store.last_test("local", "usps") is None

    store.record_test("local", "usps", LastTest(ok=True, at="2026-10-29T00:00:00Z", message="OK"))
    lt = store.last_test("local", "usps")
    assert lt == LastTest(ok=True, at="2026-10-29T00:00:00Z", message="OK")

    # A later put() must not clobber the recorded test result.
    store.put(
        "local",
        "usps",
        StoredCredential(provider="usps", environment="production", fields={"client_id": "c2"}),
    )
    assert store.last_test("local", "usps") == lt
    assert store.get("local", "usps").environment == "production"


def test_get_reconstructs_secret_fields_for_repr_masking(tmp_path):
    secret = f"client_secret_fake_{uuid.uuid4().hex}"
    store = FileCredentialStore(tmp_path / "credentials.json")
    store.put(
        "local",
        "usps",
        StoredCredential(
            provider="usps",
            environment="test",
            fields={"client_id": "c1", "client_secret": secret},
            secret_fields=frozenset({"client_secret"}),
        ),
    )
    got = store.get("local", "usps")
    assert secret not in repr(got)
    assert secret not in str(got)


def test_stored_credential_repr_masks_secret_value():
    secret = f"EZTK_fake_{uuid.uuid4().hex}"
    cred = StoredCredential(
        provider="easypost",
        environment="test",
        fields={"api_key": secret},
        secret_fields=frozenset({"api_key"}),
    )
    assert secret not in repr(cred)
    assert secret not in str(cred)
    assert "****" in repr(cred)
