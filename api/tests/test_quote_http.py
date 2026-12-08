"""Tests for the allow-listed HTTP client, Decimal money helpers, the OAuth
token cache, and `safe_log_exception` (spec §3.4, §4.4, C7, C8, C9, A-I7).
"""

import logging
import threading
import time
from decimal import Decimal

import httpx
import pytest
from palletopt_api.quotes.errors import ProviderError
from palletopt_api.quotes.http import (
    TokenCache,
    call_with_refresh,
    decode_json,
    make_client,
    safe_log_exception,
    to_cents,
)
from palletopt_api.quotes.types import Hosts, ProviderInfo

# --- fixtures ---------------------------------------------------------------

_INFO = ProviderInfo(
    name="stub",
    label="Stub",
    modes=("parcel",),
    fields=("api_key",),
    required_fields=("api_key",),
    secret_fields=frozenset({"api_key"}),
    hint_field="api_key",
    hosts={
        "test": Hosts(api="good.invalid", oauth="oauth.invalid", alternates=("alt.invalid",)),
        "production": Hosts(api="prod-good.invalid"),
    },
    help_text="x",
    signup_url="https://example.invalid/",
)


def _ok_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True, "host": request.url.host})


# --- allow-list ---------------------------------------------------------------


def test_allow_list_permits_the_api_host():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    resp = client.get("https://good.invalid/x")
    assert resp.status_code == 200


def test_allow_list_permits_oauth_and_alternate_hosts():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    assert client.get("https://oauth.invalid/token").status_code == 200
    assert client.get("https://alt.invalid/x").status_code == 200


def test_allow_list_blocks_foreign_host():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    with pytest.raises(ProviderError) as exc:
        client.get("https://evil.invalid/x")
    assert exc.value.code == "blocked_host"


def test_allow_list_blocks_http_scheme():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    with pytest.raises(ProviderError) as exc:
        client.get("http://good.invalid/x")
    assert exc.value.code == "blocked_host"


def test_allow_list_blocks_a_redirect_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://good.invalid/elsewhere"})

    client = make_client(_INFO, "test", transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc:
        client.get("https://good.invalid/x")
    assert exc.value.code == "blocked_host"


def test_allow_list_does_not_leak_across_environments():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    with pytest.raises(ProviderError) as exc:
        client.get("https://prod-good.invalid/x")
    assert exc.value.code == "blocked_host"


def test_allow_list_blocks_non_default_port():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    with pytest.raises(ProviderError) as exc:
        client.get("https://good.invalid:8443/x")
    assert exc.value.code == "blocked_host"


def test_allow_list_permits_explicit_default_port_443():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    assert client.get("https://good.invalid:443/x").status_code == 200


def test_allow_list_follows_follow_redirects_false():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    assert client.follow_redirects is False


@pytest.mark.parametrize("provider_name", ["easypost", "usps", "fedex", "loadsmart"])
@pytest.mark.parametrize("environment", ["test", "production"])
def test_allow_list_per_real_provider_and_environment(provider_name, environment):
    from palletopt_api.quotes.types import PROVIDERS

    info = PROVIDERS[provider_name]
    client = make_client(info, environment, transport=httpx.MockTransport(_ok_handler))
    hosts = info.hosts[environment]
    assert client.get(f"https://{hosts.api}/x").status_code == 200
    with pytest.raises(ProviderError):
        client.get("https://some-other-carrier.invalid/x")


def test_make_client_timeouts_and_base_url():
    client = make_client(_INFO, "test", transport=httpx.MockTransport(_ok_handler))
    assert client.timeout.connect == 3
    assert client.timeout.read == 10
    assert str(client.base_url) == "https://good.invalid"


# --- money --------------------------------------------------------------------


def test_decode_json_gives_decimal_not_float():
    resp = httpx.Response(200, text='{"amount": 2.675}')
    data = decode_json(resp)
    assert data["amount"] == Decimal("2.675")
    assert isinstance(data["amount"], Decimal)


@pytest.mark.parametrize(
    "value,expected",
    [
        (Decimal("2.675"), 268),
        (Decimal("1.005"), 101),
        ("8.2", 820),
        (Decimal("8.20"), 820),
        (8, 800),
        ("0.00", 0),
    ],
)
def test_to_cents_half_up(value, expected):
    assert to_cents(value) == expected


def test_to_cents_rejects_float():
    with pytest.raises(TypeError):
        to_cents(2.675)


def test_decode_json_then_to_cents_matches_the_spec_examples():
    resp = httpx.Response(200, text='{"rate": 2.675}')
    data = decode_json(resp)
    assert to_cents(data["rate"]) == 268
    # Proof the naive float path is wrong (A-C1): Decimal(float(2.675)) rounds to 267.
    assert to_cents(Decimal(float(data["rate"]))) == 267


# --- R20: tests can never reach the real network ----------------------------


def test_real_transport_is_blocked_by_the_autouse_no_network_fixture():
    """`make_client` without an injected `transport` uses the real
    `httpx.HTTPTransport` -- the autouse fixture in conftest.py must make
    that fail fast with `RuntimeError`, never an actual DNS/socket call,
    for every test in this suite (R20; task 7 hit EasyPost live by
    accident)."""
    client = make_client(_INFO, "test")  # no transport override
    with pytest.raises(RuntimeError, match="network disabled in tests"):
        client.get("https://good.invalid/x")


# --- token cache ----------------------------------------------------------------


def test_token_cache_reuses_until_near_expiry():
    clock = {"t": 0.0}
    cache = TokenCache(clock=lambda: clock["t"])
    calls = []

    def fetch():
        calls.append(1)
        return "tok-1", 120  # expires in 120s

    assert cache.get("local", "p", "test", fetch) == "tok-1"
    clock["t"] = 59  # still fresh (> 60s left)
    assert cache.get("local", "p", "test", fetch) == "tok-1"
    assert len(calls) == 1


def test_token_cache_refetches_inside_the_early_refresh_window():
    clock = {"t": 0.0}
    cache = TokenCache(clock=lambda: clock["t"])
    calls = []

    def fetch():
        calls.append(1)
        return f"tok-{len(calls)}", 120

    assert cache.get("local", "p", "test", fetch) == "tok-1"
    clock["t"] = 61  # only 59s left: inside the 60s early-refresh window
    assert cache.get("local", "p", "test", fetch) == "tok-2"
    assert len(calls) == 2


def test_token_cache_clear_forces_a_refetch():
    clock = {"t": 0.0}
    cache = TokenCache(clock=lambda: clock["t"])
    calls = []

    def fetch():
        calls.append(1)
        return f"tok-{len(calls)}", 120

    cache.get("local", "p", "test", fetch)
    cache.clear("local", "p")
    assert cache.get("local", "p", "test", fetch) == "tok-2"
    assert len(calls) == 2


def test_token_cache_keys_are_scoped_per_org_provider_environment():
    cache = TokenCache()
    calls = []

    def fetch():
        calls.append(1)
        return f"tok-{len(calls)}", 3600

    assert cache.get("org-a", "p", "test", fetch) != cache.get("org-b", "p", "test", fetch)
    assert len(calls) == 2
    assert cache.get("org-a", "p", "production", fetch) != cache.get("org-a", "p", "test", fetch)


def test_token_cache_single_in_flight_fetch_per_key():
    cache = TokenCache()
    calls = []
    started = threading.Event()
    release = threading.Event()

    def fetch():
        calls.append(1)
        started.set()
        release.wait(timeout=2)
        return "tok", 3600

    results = []

    def worker():
        results.append(cache.get("local", "p", "test", fetch))

    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    assert started.wait(timeout=2)
    time.sleep(0.1)  # give the other 4 threads time to queue on the fetch lock
    release.set()
    for t in threads:
        t.join(timeout=3)

    assert len(calls) == 1
    assert results == ["tok"] * 5


def test_call_with_refresh_retries_once_on_auth_failed():
    cache = TokenCache()
    fetch_calls = []

    def fetch():
        fetch_calls.append(1)
        return f"tok-{len(fetch_calls)}", 3600

    attempts = []

    def call(token):
        attempts.append(token)
        if token == "tok-1":
            raise ProviderError("auth_failed", "expired", http_status=401)
        return "success"

    result = call_with_refresh(cache, "local", "p", "test", fetch, call)
    assert result == "success"
    assert attempts == ["tok-1", "tok-2"]
    assert len(fetch_calls) == 2


def test_call_with_refresh_does_not_retry_other_errors():
    cache = TokenCache()

    def fetch():
        return "tok", 3600

    def call(token):
        raise ProviderError("rate_limited", "slow down")

    with pytest.raises(ProviderError) as exc:
        call_with_refresh(cache, "local", "p", "test", fetch, call)
    assert exc.value.code == "rate_limited"


def test_call_with_refresh_propagates_a_second_auth_failure():
    cache = TokenCache()

    def fetch():
        return "tok", 3600

    def call(token):
        raise ProviderError("auth_failed", "still bad", http_status=401)

    with pytest.raises(ProviderError) as exc:
        call_with_refresh(cache, "local", "p", "test", fetch, call)
    assert exc.value.code == "auth_failed"


# --- safe_log_exception (A-I7) --------------------------------------------------


def test_safe_log_exception_logs_type_name_only_never_the_message(caplog):
    logger = logging.getLogger("palletopt_api.quotes.test_http_logger")
    secret = "api_key=EZTK_fake_super_secret_0000"
    exc = RuntimeError(secret)
    with caplog.at_level(logging.ERROR, logger=logger.name):
        safe_log_exception(logger, "stub", exc)
    assert secret not in caplog.text
    assert "RuntimeError" in caplog.text


def test_safe_log_exception_handles_a_real_httpx_connect_error_with_a_secret(caplog):
    logger = logging.getLogger("palletopt_api.quotes.test_http_logger2")
    secret = "Basic ZmFrZV9zZWNyZXRfa2V5Og=="  # a fake Basic-auth header value

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"connection refused while sending {secret}")

    client = make_client(_INFO, "test", transport=httpx.MockTransport(handler))
    try:
        client.get("https://good.invalid/x")
        raised = None
    except httpx.ConnectError as exc:
        raised = exc

    assert raised is not None
    with caplog.at_level(logging.ERROR, logger=logger.name):
        safe_log_exception(logger, "stub", raised)
    assert secret not in caplog.text
    assert "ConnectError" in caplog.text
