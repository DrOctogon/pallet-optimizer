"""FedEx parcel adapter tests (Phase 6 task 11; spec §3.1a G-FP, §4.2, §4.4).

`httpx.MockTransport` throughout — no network. Request bodies are asserted
against committed fixtures; several response fixtures are "doc-derived"
(unconfirmed fields from `docs/research/shipping-quotes/6-parcel-contracts.md`
and `7-freight-contracts.md`), carrying a `"_source"` key this test strips
before comparing.
"""

import json
import urllib.parse
from pathlib import Path

import httpx
import pytest
from palletopt_api.quotes import engine
from palletopt_api.quotes.errors import ProviderError
from palletopt_api.quotes.http import TokenCache, make_client
from palletopt_api.quotes.models import FreightLane, Lane, ParcelPackageIn, QuoteParcelRequest
from palletopt_api.quotes.providers.base import CallContext
from palletopt_api.quotes.providers.fedex import FedExProvider
from palletopt_api.quotes.types import PROVIDERS, StoredCredential
from palletopt_solver.shipping.models import ByCarrier, CarrierParcelEstimate

FIXTURES = Path(__file__).parent / "fixtures"


def _fixture(name: str) -> dict:
    data = json.loads((FIXTURES / name).read_text())
    data.pop("_source", None)
    return data


def _cred(**fields) -> StoredCredential:
    base = {
        "client_id": "EZTK_fake_0000",
        "client_secret": "client_secret_fake",
        "account_number": "acct_fake_123",
    }
    base.update(fields)
    return StoredCredential(
        provider="fedex", environment="test", fields=base, secret_fields=frozenset({"client_secret"})
    )


def _pkg(ref: str = "c1") -> ParcelPackageIn:
    return ParcelPackageIn(
        ref=ref, length_mm=400, width_mm=300, height_mm=250, weight_kg=12, units_per_case=24
    )


def _lane(**over) -> Lane:
    base = dict(from_zip="93101", to_zip="10001")
    base.update(over)
    return Lane.model_validate(base)


def _make_ctx(handler, *, cred: StoredCredential | None = None) -> CallContext:
    transport = httpx.MockTransport(handler)
    client = make_client(PROVIDERS["fedex"], "test", transport=transport)
    return CallContext(client=client, cred=cred or _cred(), org_id="local", tokens=TokenCache())


def _ok_token(_request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=_fixture("fedex_oauth_token.json"))


@pytest.fixture(autouse=True)
def _reset_semaphore():
    """Mirrors `test_quote_engine.py`'s semaphore-draining fixture (R5):
    each test gets a fresh 4-slot semaphore."""
    yield
    while True:
        if not engine._SEMAPHORE.acquire(blocking=False):
            break
        engine._SEMAPHORE.release()
        return
    for _ in range(4):
        engine._SEMAPHORE.release()


# --- OAuth -------------------------------------------------------------------


def test_oauth_form_body_and_headers():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/oauth/token"
        captured["content_type"] = request.headers.get("content-type", "")
        captured["body"] = request.content.decode()
        return httpx.Response(200, json=_fixture("fedex_oauth_token.json"))

    ctx = _make_ctx(handler)
    token, expires_in = FedExProvider()._fetch_token(ctx)

    assert token == "fake_fedex_sandbox_token_0000"
    assert expires_in == 3600
    assert "application/x-www-form-urlencoded" in captured["content_type"]
    body = dict(urllib.parse.parse_qsl(captured["body"]))
    assert body["grant_type"] == "client_credentials"
    assert "client_id" in body
    assert "client_secret" in body


def test_token_reused_across_calls():
    oauth_calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            oauth_calls.append(1)
            return httpx.Response(200, json=_fixture("fedex_oauth_token.json"))
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    ctx = _make_ctx(handler)
    provider = FedExProvider()
    provider.parcel_rates(ctx, _lane(), _pkg())
    provider.parcel_rates(ctx, _lane(), _pkg())

    assert len(oauth_calls) == 1


def test_401_on_rate_call_refreshes_token_once_and_retries():
    oauth_calls: list[int] = []
    rate_calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            oauth_calls.append(1)
            fixture = "fedex_oauth_token.json" if len(oauth_calls) == 1 else "fedex_oauth_token_2.json"
            return httpx.Response(200, json=_fixture(fixture))
        rate_calls.append(1)
        if len(rate_calls) == 1:
            return httpx.Response(401, json={"errors": [{"code": "NOT.AUTHORIZED", "message": "bad token"}]})
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    ctx = _make_ctx(handler)
    lines = FedExProvider().parcel_rates(ctx, _lane(), _pkg())

    assert len(oauth_calls) == 2
    assert len(rate_calls) == 2
    assert lines[0].amount_cents == 268


# --- request body (ZIP-only / city+state, rounding) --------------------------


def test_request_body_zip_only_matches_fixture():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    ctx = _make_ctx(handler)
    FedExProvider().parcel_rates(ctx, _lane(), _pkg())

    assert captured["body"] == _fixture("fedex_rate_request_zip_only.json")


def test_request_body_with_city_state_matches_fixture():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    ctx = _make_ctx(handler)
    lane = _lane(
        from_city="Santa Barbara",
        from_state="CA",
        to_city="New York",
        to_state="NY",
        residential=True,
        ship_date="2026-11-05",
    )
    FedExProvider().parcel_rates(ctx, lane, _pkg())

    assert captured["body"] == _fixture("fedex_rate_request_city_state.json")


def test_dims_and_weight_round_up():
    """400x300x250 mm, 12 kg -> 16x12x10 in, 26.5 lb (C1/C8: Decimal, ROUND_CEILING)."""
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    ctx = _make_ctx(handler)
    FedExProvider().parcel_rates(ctx, _lane(), _pkg())

    items = captured["body"]["requestedShipment"]["requestedPackageLineItems"][0]
    assert items["dimensions"] == {"length": 16, "width": 12, "height": 10, "units": "IN"}
    assert items["weight"] == {"units": "LB", "value": 26.5}


# --- ACCOUNT vs LIST, surcharges, sub-cent money ------------------------------


def test_account_rate_selected_and_list_rate_in_notes_subcent():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    ctx = _make_ctx(handler)
    lines = FedExProvider().parcel_rates(ctx, _lane(), _pkg())

    assert len(lines) == 1
    line = lines[0]
    assert line.amount_cents == 268  # Decimal("2.675") half-up -> 268 cents (never a binary float)
    assert line.rate_kind == "account"
    assert line.service_code == "FEDEX_GROUND"
    assert "List $3.50" in line.notes


def test_falls_back_to_first_rated_detail_when_no_account_type():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(200, json=_fixture("fedex_rate_response_no_account_fallback.json"))

    ctx = _make_ctx(handler)
    lines = FedExProvider().parcel_rates(ctx, _lane(), _pkg())

    assert lines[0].amount_cents == 999
    assert lines[0].rate_kind == "account"  # our wire's rate_kind, not FedEx's rateType


def test_surcharges_go_into_notes_doc_derived():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(200, json=_fixture("fedex_rate_response_surcharge.json"))

    ctx = _make_ctx(handler)
    lines = FedExProvider().parcel_rates(ctx, _lane(), _pkg())

    notes = lines[0].notes
    assert "Residential Delivery $4.95" in notes
    assert "Fuel $1.25" in notes
    assert "List $24.00" in notes


# --- transit (optional, doc-derived) ------------------------------------------


def test_missing_transit_fields_are_tolerated():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    ctx = _make_ctx(handler)
    lines = FedExProvider().parcel_rates(ctx, _lane(), _pkg())

    assert lines[0].transit_days is None
    assert lines[0].delivery_date is None


def test_transit_fields_extracted_when_present_doc_derived():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(200, json=_fixture("fedex_rate_response_with_transit.json"))

    ctx = _make_ctx(handler)
    lines = FedExProvider().parcel_rates(ctx, _lane(), _pkg())

    assert lines[0].transit_days == 3
    assert lines[0].delivery_date == "2026-11-10"


def test_empty_rate_reply_details_is_no_rates():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(200, json=_fixture("fedex_rate_response_no_rates.json"))

    ctx = _make_ctx(handler)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "no_rates"


# --- error mapping -------------------------------------------------------------


def test_city_state_error_maps_to_invalid_request_with_fixed_message():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(422, json=_fixture("fedex_error_city_state.json"))

    ctx = _make_ctx(handler)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "invalid_request"
    assert exc_info.value.message == "FedEx needs city and state for this lane"


def test_generic_422_maps_to_invalid_request():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(422, json=_fixture("fedex_error_generic.json"))

    ctx = _make_ctx(handler)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "invalid_request"
    assert exc_info.value.message == "Package dimensions are invalid"


def test_401_without_successful_retry_maps_to_auth_failed():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(401, json={"errors": [{"code": "NOT.AUTHORIZED", "message": "token invalid"}]})

    ctx = _make_ctx(handler)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "auth_failed"


def test_429_maps_to_rate_limited_with_retry_after():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(
            429,
            headers={"Retry-After": "30"},
            json={"errors": [{"code": "TOO.MANY.REQUESTS", "message": "slow down"}]},
        )

    ctx = _make_ctx(handler)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "rate_limited"
    assert exc_info.value.retry_after_s == 30


def test_500_maps_to_carrier_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(500, json={"errors": [{"code": "SERVER.ERROR", "message": "internal error"}]})

    ctx = _make_ctx(handler)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "carrier_unavailable"


def test_connect_error_maps_to_carrier_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        raise httpx.ConnectError("connection refused")

    ctx = _make_ctx(handler)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "carrier_unavailable"


# --- LTL / FTL gating (G-FX; FTL isn't a FedEx product) -----------------------


def test_ltl_and_ftl_are_provider_not_available():
    ctx = _make_ctx(lambda request: httpx.Response(404, json={}))
    provider = FedExProvider()
    lane = FreightLane.model_validate({"from_zip": "93101", "to_zip": "10001", "pickup_date": "2026-11-05"})

    with pytest.raises(ProviderError) as ltl_exc:
        provider.ltl_rates(ctx, lane, [])
    assert ltl_exc.value.code == "provider_not_available"
    assert ltl_exc.value.message == "FedEx Freight: available after connection setup"

    with pytest.raises(ProviderError) as ftl_exc:
        provider.ftl_rates(ctx, lane, [])
    assert ftl_exc.value.code == "provider_not_available"


# --- test_connection -----------------------------------------------------------


def test_connection_ok_message():
    ctx = _make_ctx(_ok_token)
    assert FedExProvider().test_connection(ctx) == "FedEx OK"


def test_connection_with_freight_account_number_appends_ltl_note():
    ctx = _make_ctx(_ok_token, cred=_cred(freight_account_number="freight_acct_fake_1"))
    assert FedExProvider().test_connection(ctx) == "FedEx OK; LTL check after FedEx Freight setup"


# --- engine wiring (end-to-end) -----------------------------------------------


class _DictStore:
    def __init__(self, creds: dict):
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


def _by_carrier() -> ByCarrier:
    est = CarrierParcelEstimate(
        dims_in=(16, 12, 10),
        cube_in3=1920,
        actual_lb=26.4554714522,
        actual_lb_up=27,
        dim_lb=None,
        billable_lb=27,
        flags=[],
        notes=[],
    )
    return ByCarrier(fedex=est, ups=est, usps=est)


def test_engine_run_parcel_end_to_end():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            return _ok_token(request)
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    store = _DictStore({"fedex": _cred()})
    req = QuoteParcelRequest.model_validate(
        {
            "schema_version": 1,
            "tool": "case",
            "lane": {"from_zip": "93101", "to_zip": "10001"},
            "packages": [
                {
                    "ref": "c1",
                    "length_mm": 400,
                    "width_mm": 300,
                    "height_mm": 250,
                    "weight_kg": 12,
                    "units_per_case": 24,
                }
            ],
        }
    )

    result = engine.run_parcel(
        "local",
        store,
        req,
        infos={"fedex": PROVIDERS["fedex"]},
        estimate_package=lambda pkg: _by_carrier(),
        transports={"fedex": httpx.MockTransport(handler)},
    )

    assert result.errors == []
    assert len(result.packages[0].lines) == 1
    line = result.packages[0].lines[0]
    assert line.provider == "fedex"
    assert line.amount_cents == 268


# --- R25: a carrier echoing the request/credential back must never leak ----


_ECHO_SECRET = "fedex-client-secret-abcdef123456"


def _echo_ctx(status_code: int) -> CallContext:
    """A carrier echoing the OAuth token request's own form body back
    into a 4xx/5xx error (the review's C1 repro)."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            body_text = request.content.decode("utf-8", errors="replace")
            return httpx.Response(
                status_code,
                json={"errors": [{"code": "BAD.CREDS", "message": f"invalid: {body_text}"}]},
            )
        return httpx.Response(200, json=_fixture("fedex_rate_response_account_list_subcent.json"))

    cred = StoredCredential(
        provider="fedex",
        environment="test",
        fields={
            "client_id": "fedex-client-id-l33t",
            "client_secret": _ECHO_SECRET,
            "account_number": "acct_fake_123",
        },
        secret_fields=frozenset({"client_secret"}),
    )
    return _make_ctx(handler, cred=cred)


@pytest.mark.parametrize("status_code", [400, 401, 500])
def test_parcel_rates_oauth_echoed_body_never_leaks_secret(status_code):
    ctx = _echo_ctx(status_code)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().parcel_rates(ctx, _lane(), _pkg())
    assert _ECHO_SECRET not in exc_info.value.message
    assert "[redacted]" in exc_info.value.message


@pytest.mark.parametrize("status_code", [400, 401, 500])
def test_connection_oauth_echoed_body_never_leaks_secret(status_code):
    ctx = _echo_ctx(status_code)
    with pytest.raises(ProviderError) as exc_info:
        FedExProvider().test_connection(ctx)
    assert _ECHO_SECRET not in exc_info.value.message
