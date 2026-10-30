"""Tests for the USPS Domestic Prices v3 adapter (spec §3.1, §3.1a, §4.2,
§4.4), using `httpx.MockTransport` and the fixtures in `fixtures/usps_*.json`
(no network). Request/response field names come only from the committed
OpenAPI excerpts (`docs/research/shipping-quotes/usps-{prices,oauth}-v3.yaml`).
"""

import json
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
from palletopt_api.quotes import engine
from palletopt_api.quotes.errors import ProviderError
from palletopt_api.quotes.http import TokenCache, make_client
from palletopt_api.quotes.models import Lane, ParcelPackageIn, QuoteParcelRequest
from palletopt_api.quotes.providers import usps as usps_module
from palletopt_api.quotes.providers.base import CallContext
from palletopt_api.quotes.providers.usps import UspsProvider
from palletopt_api.quotes.types import PROVIDERS, StoredCredential
from palletopt_solver.shipping.models import ByCarrier, CarrierParcelEstimate

FIXTURES = Path(__file__).parent / "fixtures"


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _cred(environment: str = "test") -> StoredCredential:
    return StoredCredential(
        provider="usps",
        environment=environment,
        fields={"client_id": "EZTK_fake_client_0000", "client_secret": "client_secret_fake"},
        secret_fields=frozenset({"client_secret"}),
    )


def _lane(ship_date: date | None = date(2026, 11, 2)) -> Lane:
    return Lane(from_zip="93101", to_zip="10001", ship_date=ship_date)


def _pkg(ref: str = "c1") -> ParcelPackageIn:
    return ParcelPackageIn(
        ref=ref, length_mm=400, width_mm=300, height_mm=250, weight_kg=12, units_per_case=24
    )


def _ctx(transport: httpx.MockTransport, tokens: TokenCache | None = None) -> CallContext:
    client = make_client(PROVIDERS["usps"], "test", transport=transport)
    return CallContext(client=client, cred=_cred(), org_id="local", tokens=tokens or TokenCache())


def _json_body(request: httpx.Request) -> dict:
    return json.loads(request.content)


_PRIMARY_HOST = PROVIDERS["usps"].hosts["test"].api
_ALT_HOST = PROVIDERS["usps"].hosts["test"].alternates[0]
_TOKEN_PATH = "/oauth2/v3/token"
_RATES_PATH = "/total-rates/search"


# --- OAuth --------------------------------------------------------------------


def test_oauth_request_body_and_headers():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.url.host == _PRIMARY_HOST
        assert request.method == "POST"
        assert request.url.path == _TOKEN_PATH
        assert request.headers.get("content-type", "").startswith("application/json")
        body = _json_body(request)
        assert body == {
            "grant_type": "client_credentials",
            "client_id": "EZTK_fake_client_0000",
            "client_secret": "client_secret_fake",
        }
        return httpx.Response(200, json=_fixture("usps_oauth_token.json"))

    provider = UspsProvider()
    ctx = _ctx(httpx.MockTransport(handler))
    message = provider.test_connection(ctx)
    assert message == "USPS OK"
    assert len(calls) == 1


def test_token_reused_across_two_packages():
    token_calls = []
    rates_calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            token_calls.append(request)
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        rates_calls.append(request)
        assert request.headers["Authorization"] == "Bearer FAKE.USPS.TOKEN-0000000000"
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    tokens = TokenCache()
    transport = httpx.MockTransport(handler)
    provider = UspsProvider()
    provider.parcel_rates(_ctx(transport, tokens), _lane(), _pkg("c1"))
    provider.parcel_rates(_ctx(transport, tokens), _lane(), _pkg("c2"))

    assert len(token_calls) == 1
    assert len(rates_calls) == 2


def test_401_triggers_one_refresh_and_retry():
    token_calls = []
    rates_calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            token_calls.append(request)
            fixture = "usps_oauth_token.json" if len(token_calls) == 1 else "usps_oauth_token_2.json"
            return httpx.Response(200, json=_fixture(fixture))
        rates_calls.append(request)
        if len(rates_calls) == 1:
            return httpx.Response(401, json=_fixture("usps_error_401.json"))
        assert request.headers["Authorization"] == "Bearer FAKE.USPS.TOKEN-1111111111"
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())

    assert len(token_calls) == 2
    assert len(rates_calls) == 2
    assert lines


# --- rates request / normalisation ---------------------------------------------


def test_rates_request_body_matches_fixture_rounding_up():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        seen.append(_json_body(request))
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    provider = UspsProvider()
    provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())

    assert len(seen) == 1
    assert seen[0] == _fixture("usps_total_rates_request.json")


def test_one_call_returns_all_three_mail_classes():
    rates_calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        rates_calls.append(request)
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())

    assert len(rates_calls) == 1  # ONE call per package for all mail classes
    assert {line.service_code for line in lines} == {
        "DUXP0XXXUC01080",
        "DVPP0XXXUC01080",
        "DVEX0XXXUC01080",
    }
    assert all(line.rate_kind == "account" for line in lines)
    assert all(line.environment == "test" for line in lines)
    assert all(line.package_ref == "c1" for line in lines)
    ground = next(line for line in lines if line.service_code == "DUXP0XXXUC01080")
    assert ground.amount_cents == 865  # totalBasePrice 8.65 (base price + the itemised fee)
    assert any("Nonstandard Length > 22 $4.00" in note for note in ground.notes)
    assert any("Contract rate not found" in note for note in ground.notes)


def test_subcent_price_uses_decimal_not_float():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        return httpx.Response(200, json=_fixture("usps_total_rates_subcent.json"))

    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())

    assert len(lines) == 1
    assert lines[0].amount_cents == 268  # Decimal('2.675') half-up -> 268, never the float-rounded 267


# --- RETAIL fallback (A-I5) -----------------------------------------------------


def test_retail_fallback_path_on_price_type_error():
    rates_bodies = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        body = _json_body(request)
        rates_bodies.append(body)
        if body["priceType"] == "COMMERCIAL":
            return httpx.Response(400, json=_fixture("usps_error_price_type.json"))
        assert body["priceType"] == "RETAIL"
        return httpx.Response(200, json=_fixture("usps_total_rates_response_retail.json"))

    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())

    assert len(rates_bodies) == 2
    assert rates_bodies[1] == _fixture("usps_total_rates_request_retail.json")
    assert len(lines) == 1
    assert lines[0].rate_kind == "retail"
    assert lines[0].amount_cents == 950


def test_generic_400_does_not_trigger_retail_fallback():
    rates_calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        rates_calls.append(request)
        return httpx.Response(400, json=_fixture("usps_error_invalid_request.json"))

    provider = UspsProvider()
    with pytest.raises(ProviderError) as exc:
        provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())

    assert exc.value.code == "invalid_request"
    assert len(rates_calls) == 1  # no fallback retry for a non-priceType 400


# --- mailingDate window (R22) ---------------------------------------------------


def test_mailing_date_within_window_unchanged(monkeypatch):
    frozen_today = date(2026, 11, 1)
    monkeypatch.setattr(usps_module, "_today", lambda: frozen_today)
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        seen.append(_json_body(request))
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    ship_date = frozen_today + timedelta(days=3)
    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(ship_date), _pkg())

    assert seen[0]["mailingDate"] == ship_date.isoformat()
    assert all(not any("USPS priced for" in note for note in line.notes) for line in lines)


def test_mailing_date_beyond_window_clamped_with_note(monkeypatch):
    frozen_today = date(2026, 11, 1)
    monkeypatch.setattr(usps_module, "_today", lambda: frozen_today)
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        seen.append(_json_body(request))
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    ship_date = frozen_today + timedelta(days=20)
    clamped_date = frozen_today + timedelta(days=7)
    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(ship_date), _pkg())

    assert seen[0]["mailingDate"] == clamped_date.isoformat()
    expected_note = f"USPS priced for {clamped_date.isoformat()} (USPS prices up to 7 days ahead)"
    assert lines
    assert all(expected_note in line.notes for line in lines)


def test_mailing_date_none_defaults_to_today(monkeypatch):
    frozen_today = date(2026, 11, 1)
    monkeypatch.setattr(usps_module, "_today", lambda: frozen_today)
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        seen.append(_json_body(request))
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(None), _pkg())

    assert seen[0]["mailingDate"] == frozen_today.isoformat()
    assert all(not any("USPS priced for" in note for note in line.notes) for line in lines)


# --- host fallback (spec §3.1a) -------------------------------------------------


def test_host_fallback_on_404():
    hosts_seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        hosts_seen.append(request.url.host)
        if request.url.host == _PRIMARY_HOST:
            return httpx.Response(404, text="not found")
        assert request.url.host == _ALT_HOST
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())

    assert hosts_seen == [_PRIMARY_HOST, _ALT_HOST]
    assert all(f"USPS host: {_ALT_HOST}" in line.notes for line in lines)


def test_host_fallback_on_connect_error():
    hosts_seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        hosts_seen.append(request.url.host)
        if request.url.host == _PRIMARY_HOST:
            raise httpx.ConnectError("name resolution failed")
        assert request.url.host == _ALT_HOST
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    provider = UspsProvider()
    lines = provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())

    assert hosts_seen == [_PRIMARY_HOST, _ALT_HOST]
    assert all(f"USPS host: {_ALT_HOST}" in line.notes for line in lines)


def test_test_connection_host_fallback_on_connect_error():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == _PRIMARY_HOST:
            raise httpx.ConnectError("name resolution failed")
        assert request.url.host == _ALT_HOST
        return httpx.Response(200, json=_fixture("usps_oauth_token.json"))

    provider = UspsProvider()
    message = provider.test_connection(_ctx(httpx.MockTransport(handler)))
    assert message == "USPS OK"


# --- error mapping (provider-guide) ---------------------------------------------


def test_auth_failed_on_persistent_401():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        return httpx.Response(401, json=_fixture("usps_error_401.json"))

    provider = UspsProvider()
    with pytest.raises(ProviderError) as exc:
        provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())
    assert exc.value.code == "auth_failed"


def test_rate_limited_with_retry_after():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        return httpx.Response(429, headers={"Retry-After": "30"}, json=_fixture("usps_error_429.json"))

    provider = UspsProvider()
    with pytest.raises(ProviderError) as exc:
        provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())
    assert exc.value.code == "rate_limited"
    assert exc.value.retry_after_s == 30


def test_carrier_unavailable_on_5xx():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        return httpx.Response(503, text="service unavailable")

    provider = UspsProvider()
    with pytest.raises(ProviderError) as exc:
        provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())
    assert exc.value.code == "carrier_unavailable"


def test_no_rates_on_empty_rate_options():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        return httpx.Response(200, json=_fixture("usps_total_rates_empty.json"))

    provider = UspsProvider()
    with pytest.raises(ProviderError) as exc:
        provider.parcel_rates(_ctx(httpx.MockTransport(handler)), _lane(), _pkg())
    assert exc.value.code == "no_rates"


def test_oauth_connect_error_maps_to_carrier_unavailable_without_fallback_hosts(monkeypatch):
    """When both the primary and the (only) alternate host fail to connect,
    the exception propagates as `carrier_unavailable`, never a bare
    `httpx.ConnectError` (A-I7: adapters never raise bare exceptions)."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("name resolution failed")

    provider = UspsProvider()
    with pytest.raises(ProviderError) as exc:
        provider.test_connection(_ctx(httpx.MockTransport(handler)))
    assert exc.value.code == "carrier_unavailable"


# --- engine wiring (provider-guide) ---------------------------------------------


@pytest.fixture(autouse=True)
def _reset_semaphore():
    """Mirrors `api/tests/test_quote_engine.py`'s autouse fixture: each test
    gets a fresh 4-slot semaphore; a crashed prior test must never leave a
    slot permanently held."""
    yield
    while True:
        if not engine._SEMAPHORE.acquire(blocking=False):
            break
        engine._SEMAPHORE.release()
        return
    for _ in range(4):
        engine._SEMAPHORE.release()


class _DictStore:
    def __init__(self, creds: dict[str, StoredCredential]):
        self._creds = creds

    def get(self, org_id, provider):
        return self._creds.get(provider)

    def put(self, org_id, provider, cred):
        self._creds[provider] = cred

    def delete(self, org_id, provider):
        self._creds.pop(provider, None)

    def list(self, org_id):
        return list(self._creds.values())

    def record_test(self, org_id, provider, result):
        pass

    def last_test(self, org_id, provider):
        return None


def _stub_estimate_package(pkg: ParcelPackageIn) -> ByCarrier:
    est = CarrierParcelEstimate(
        dims_in=(16, 12, 10),
        cube_in3=1920,
        actual_lb=26.5,
        actual_lb_up=27,
        dim_lb=None,
        billable_lb=27,
        flags=[],
        notes=[],
    )
    return ByCarrier(fedex=est, ups=est, usps=est)


def test_engine_run_parcel_end_to_end_with_usps_mock_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            return httpx.Response(200, json=_fixture("usps_oauth_token.json"))
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    store = _DictStore({"usps": _cred()})
    req = QuoteParcelRequest(
        schema_version=1,
        tool="case",
        lane={"from_zip": "93101", "to_zip": "10001", "ship_date": "2026-11-02"},
        packages=[
            {
                "ref": "c1",
                "length_mm": 400,
                "width_mm": 300,
                "height_mm": 250,
                "weight_kg": 12,
                "units_per_case": 24,
            }
        ],
        providers=["usps"],
    )

    result = engine.run_parcel(
        "local",
        store,
        req,
        infos=PROVIDERS,
        estimate_package=_stub_estimate_package,
        transports={"usps": httpx.MockTransport(handler)},
    )

    assert result.errors == []
    assert len(result.packages) == 1
    lines = result.packages[0].lines
    assert len(lines) == 3
    assert all(line.provider == "usps" for line in lines)
    assert result.packages[0].cheapest is not None


# --- R25: a carrier echoing the request/credential back must never leak ----


_ECHO_SECRET = "usps-client-secret-zyxwvu987654"


def _echo_ctx(status_code: int) -> CallContext:
    """A carrier (or a WAF/debug page in front of it) echoing the OAuth
    token request's own form body back into a 4xx/5xx error -- the
    review's C1 repro, re-run against the real adapter."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _TOKEN_PATH:
            body_text = request.content.decode("utf-8", errors="replace")
            return httpx.Response(
                status_code,
                json={"error": {"message": f"bad credentials: {body_text}", "errors": []}},
            )
        return httpx.Response(200, json=_fixture("usps_total_rates_response.json"))

    cred = StoredCredential(
        provider="usps",
        environment="test",
        fields={"client_id": "usps-client-id", "client_secret": _ECHO_SECRET},
        secret_fields=frozenset({"client_secret"}),
    )
    client = make_client(PROVIDERS["usps"], "test", transport=httpx.MockTransport(handler))
    return CallContext(client=client, cred=cred, org_id="local", tokens=TokenCache())


@pytest.mark.parametrize("status_code", [400, 401, 500])
def test_parcel_rates_oauth_echoed_body_never_leaks_secret(status_code):
    ctx = _echo_ctx(status_code)
    with pytest.raises(ProviderError) as exc_info:
        UspsProvider().parcel_rates(ctx, _lane(), _pkg())
    assert _ECHO_SECRET not in exc_info.value.message
    assert "[redacted]" in exc_info.value.message


@pytest.mark.parametrize("status_code", [400, 401, 500])
def test_connection_oauth_echoed_body_never_leaks_secret(status_code):
    ctx = _echo_ctx(status_code)
    with pytest.raises(ProviderError) as exc_info:
        UspsProvider().test_connection(ctx)
    assert _ECHO_SECRET not in exc_info.value.message
