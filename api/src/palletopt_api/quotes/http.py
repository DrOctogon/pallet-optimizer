"""Allow-listed HTTP client, Decimal money helpers, and the OAuth token
cache (spec §3.4, §4.4, C7, C8, C9).

- `make_client` returns one `httpx.Client` scoped to a single provider and
  environment. A transport wrapper rejects any request whose host isn't in
  that provider+environment's allow-list (`PROVIDERS[...].hosts`), any
  non-https scheme, and any 3xx response, all as `ProviderError("blocked_host")`.
  This is defence against SSRF and against a stray carrier redirect leaking
  our Authorization header to an arbitrary host.
- `decode_json`/`to_cents` are C8's money path: never `response.json()` (it
  round-trips through a binary float), always `json.loads(text,
  parse_float=Decimal)` then half-up rounding into integer cents.
- `TokenCache` holds one OAuth token per (org, provider, environment) in
  memory, refreshing 60 s before expiry, with a single in-flight fetch per
  key so concurrent callers don't hammer the token endpoint.
- `call_with_refresh` is the adapter-side retry-once-on-401 pattern.
- `safe_log_exception` is the ONLY way an adapter exception may reach a log:
  it logs `type(exc).__name__` and nothing else — never `str(exc)`,
  `repr(exc)`, or a traceback, because a carrier exception can carry a
  secret (e.g. EasyPost's API key travels as the Basic-auth username, so an
  `httpx.ConnectError`'s message can contain it) (A-I7).
"""

from __future__ import annotations

import base64
import json
import logging
import threading
import time
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Any

import httpx

from .errors import ProviderError
from .types import Environment, ProviderInfo

if TYPE_CHECKING:
    from .types import StoredCredential

TOKEN_EARLY_REFRESH_S = 60

# R25 (A2-C1): field names that may double as a Basic-auth / OAuth
# "username" alongside a secret, for computing the combined
# `base64(f"{user}:{secret}")` Basic-auth form.
_USERNAME_FIELD_CANDIDATES = ("client_id", "username")

# A secret shorter than this is never redacted on its own (it's too
# likely to collide with ordinary text); `routes_carriers.py`'s R15
# length gate already keeps every *stored* secret well above this.
_MIN_REDACTABLE_SECRET_LEN = 4


def _b64(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def redact_secrets(text: str | None, cred: StoredCredential) -> str | None:
    """Replace every occurrence of one of `cred`'s secret field values in
    `text` -- plus its HTTP-Basic base64 forms (`base64(secret + ":")` and,
    when a `client_id`/`username` field is also set, `base64(user + ":" +
    secret)`) and its URL-encoded form -- with `"[redacted]"` (R25).

    Every carrier-derived string (an adapter's error message, a `no_rates`
    note, an itemised surcharge/fee note, ...) must be passed through this
    BEFORE it becomes part of a `ProviderError` or any other user-visible
    text, in case the carrier's own response happens to echo the request
    (or the credential) back.

    Idempotent (running it twice changes nothing further); tolerates
    `text` being `None`/empty and a `cred` with no secret fields set.
    """
    if not text:
        return text
    secret_values = {
        value
        for field_name in cred.secret_fields
        if (value := cred.fields.get(field_name)) and len(value) >= _MIN_REDACTABLE_SECRET_LEN
    }
    if not secret_values:
        return text
    usernames = [cred.fields[name] for name in _USERNAME_FIELD_CANDIDATES if cred.fields.get(name)]
    forms: set[str] = set()
    for secret in secret_values:
        forms.add(secret)
        forms.add(_b64(f"{secret}:"))
        forms.add(urllib.parse.quote(secret, safe=""))
        for user in usernames:
            forms.add(_b64(f"{user}:{secret}"))
    redacted = text
    for form in sorted(forms, key=len, reverse=True):
        if form:
            redacted = redacted.replace(form, "[redacted]")
    return redacted


def _allowed_hosts(info: ProviderInfo, environment: Environment) -> frozenset[str]:
    hosts = info.hosts[environment]
    allowed = {hosts.api}
    if hosts.oauth:
        allowed.add(hosts.oauth)
    allowed.update(hosts.alternates)
    return frozenset(allowed)


class _AllowListTransport(httpx.BaseTransport):
    """Wraps a real (or mock, in tests) transport; raises `blocked_host`
    for any disallowed host/scheme before the request reaches it, and for
    any 3xx response it returns (defence in depth even with
    `follow_redirects=False`)."""

    def __init__(self, inner: httpx.BaseTransport, allowed_hosts: frozenset[str]) -> None:
        self._inner = inner
        self._allowed_hosts = allowed_hosts

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self._check(request)
        response = self._inner.handle_request(request)
        if 300 <= response.status_code < 400:
            raise ProviderError("blocked_host", f"redirect blocked ({response.status_code})")
        return response

    def _check(self, request: httpx.Request) -> None:
        url = request.url
        if url.scheme != "https":
            raise ProviderError("blocked_host", f"scheme not allowed: {url.scheme!r}")
        if url.host not in self._allowed_hosts:
            raise ProviderError("blocked_host", f"host not allowed: {url.host!r}")
        if url.port not in (None, 443):
            raise ProviderError("blocked_host", f"port not allowed: {url.port!r}")

    def close(self) -> None:
        self._inner.close()


def make_client(
    info: ProviderInfo,
    environment: Environment,
    *,
    transport: httpx.BaseTransport | None = None,
) -> httpx.Client:
    """One `httpx.Client` for a single provider + environment (§3.4): 3 s
    connect / 10 s read timeouts, no redirects, host allow-listed from
    `PROVIDERS`. `transport` is the inner transport (an `httpx.MockTransport`
    in tests); real traffic uses the default `httpx.HTTPTransport`."""
    hosts = info.hosts[environment]
    inner = transport if transport is not None else httpx.HTTPTransport()
    wrapped = _AllowListTransport(inner, _allowed_hosts(info, environment))
    return httpx.Client(
        base_url=f"https://{hosts.api}",
        timeout=httpx.Timeout(10, connect=3),
        follow_redirects=False,
        transport=wrapped,
    )


def decode_json(resp: httpx.Response) -> Any:
    """`json.loads` from the response's literal text with `parse_float=Decimal`
    (C8): a carrier's `2.675` becomes `Decimal('2.675')` exactly, never the
    binary-float-rounded value `response.json()` would give."""
    return json.loads(resp.text, parse_float=Decimal)


def to_cents(value: Decimal | str | int) -> int:
    """Half-up rounding of a decimal dollar amount into integer cents (C8).
    `Decimal('2.675') -> 268`, `Decimal('1.005') -> 101`, `'8.2' -> 820`.
    Floats are rejected with `TypeError`: a float's decimal text is already
    lossy (`Decimal(2.675) == Decimal('2.67499999999999982236431605997495353221893310546875')`),
    so the caller must pass the carrier's literal text, a `Decimal`, or an `int`.
    """
    if isinstance(value, float):
        raise TypeError("to_cents() rejects float; pass Decimal, str, or int (C8)")
    dec = value if isinstance(value, Decimal) else Decimal(str(value))
    return int((dec * 100).to_integral_value(rounding=ROUND_HALF_UP))


@dataclass
class _TokenEntry:
    token: str
    expires_at: float


class TokenCache:
    """In-memory OAuth token cache keyed by (org_id, provider, environment)
    (§3.4). A token is reused until `TOKEN_EARLY_REFRESH_S` before its
    expiry. Concurrent callers for the same key share one in-flight fetch."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._entries: dict[tuple[str, str, str], _TokenEntry] = {}
        self._inflight: dict[tuple[str, str, str], threading.Lock] = {}

    def _fresh(self, key: tuple[str, str, str]) -> bool:
        entry = self._entries.get(key)
        if entry is None:
            return False
        return entry.expires_at - self._clock() > TOKEN_EARLY_REFRESH_S

    def get(
        self,
        org_id: str,
        provider: str,
        environment: str,
        fetch: Callable[[], tuple[str, int]],
    ) -> str:
        key = (org_id, provider, environment)
        with self._lock:
            if self._fresh(key):
                return self._entries[key].token
            fetch_lock = self._inflight.setdefault(key, threading.Lock())
        with fetch_lock:
            with self._lock:
                if self._fresh(key):
                    return self._entries[key].token
            try:
                token, expires_in_s = fetch()
                now = self._clock()
                with self._lock:
                    self._entries[key] = _TokenEntry(token=token, expires_at=now + expires_in_s)
                return token
            finally:
                with self._lock:
                    if self._inflight.get(key) is fetch_lock:
                        del self._inflight[key]

    def clear(self, org_id: str, provider: str) -> None:
        with self._lock:
            for key in [k for k in self._entries if k[0] == org_id and k[1] == provider]:
                del self._entries[key]


def call_with_refresh(
    tokens: TokenCache,
    org_id: str,
    provider: str,
    environment: str,
    fetch: Callable[[], tuple[str, int]],
    call: Callable[[str], Any],
) -> Any:
    """Call `call(token)` with a cached token; on `ProviderError("auth_failed")`
    (a 401), clear the cache, fetch a fresh token, and retry exactly once."""
    token = tokens.get(org_id, provider, environment, fetch)
    try:
        return call(token)
    except ProviderError as exc:
        if exc.code != "auth_failed":
            raise
        tokens.clear(org_id, provider)
        token = tokens.get(org_id, provider, environment, fetch)
        return call(token)


def safe_log_exception(logger: logging.Logger, provider: str, exc: BaseException) -> None:
    """Log only `type(exc).__name__`, never `str(exc)`, `repr(exc)` or a
    traceback: an adapter exception can carry a secret (A-I7)."""
    logger.error("quote provider %s adapter raised %s", provider, type(exc).__name__)
