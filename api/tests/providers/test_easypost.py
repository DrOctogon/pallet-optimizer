"""Tests for the EasyPost parcel-rate adapter (plan Task 9; provider-guide).

Uses `httpx.MockTransport` only — no network. Fixtures live in
`fixtures/easypost_*.json`; any fixture carrying a top-level `_source`
key is doc-derived/synthetic rather than a verbatim vendor example (see
`task-9-report.md`); that key is stripped before use where it would
otherwise be compared against an outgoing request body.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from palletopt_api.quotes import engine
from palletopt_api.quotes.errors import ProviderError
from palletopt_api.quotes.http import TokenCache, make_client
from palletopt_api.quotes.models import Lane, ParcelPackageIn, QuoteParcelRequest
from palletopt_api.quotes.providers.base import CallContext
from palletopt_api.quotes.providers.easypost import EasyPostProvider
from palletopt_api.quotes.types import PROVIDERS, StoredCredential
from palletopt_solver.shipping.models import ByCarrier, CarrierParcelEstimate

FIXTURES = Path(__file__).parent / "fixtures"


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _without_source(data: dict) -> dict:
    return {k: v for k, v in data.items() if k != "_source"}


def _cred(environment: str = "test", api_key: str = "EZTK_fake_0000") -> StoredCredential:
    return StoredCredential(
        provider="easypost",
        environment=environment,
        fields={"api_key": api_key},
        secret_fields=frozenset({"api_key"}),
    )


def _ctx(transport: httpx.MockTransport, environment: str = "test") -> CallContext:
    client = make_client(PROVIDERS["easypost"], environment, transport=transport)
    return CallContext(client=client, cred=_cred(environment), org_id="local", tokens=TokenCache())


def _pkg(ref: str = "c1", weight_kg: float = 12.0) -> ParcelPackageIn:
    return ParcelPackageIn(
        ref=ref, length_mm=400, width_mm=300, height_mm=250, weight_kg=weight_kg, units_per_case=1
    )


def _lane(residential: bool = False) -> Lane:
    return Lane(from_zip="93101", to_zip="10001", residential=residential)


def _json_response(status_code: int, payload: dict, headers: dict | None = None) -> httpx.Response:
    return httpx.Response(status_code, json=payload, headers=headers or {})


@pytest.fixture(autouse=True)
def _reset_semaphore():
    """Mirrors test_quote_engine.py's autouse fixture (provider-guide): a
    crashed prior test must never leave an engine semaphore slot held."""
    yield
    while True:
        if not engine._SEMAPHORE.acquire(blocking=False):
            break
        engine._SEMAPHORE.release()
        return
    for _ in range(4):
        engine._SEMAPHORE.release()


# --- request shape -----------------------------------------------------------


def test_parcel_rates_request_matches_fixture():
    expected = _without_source(_fixture("easypost_request_case1.json"))
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["auth_header_present"] = "authorization" in {k.lower() for k in request.headers}
        captured["body"] = json.loads(request.content)
        return _json_response(200, _fixture("easypost_rates_response.json"))

    ctx = _ctx(httpx.MockTransport(handler))
    lines = EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())

    assert captured["method"] == "POST"
    assert captured["path"] == "/beta/rates"
    assert captured["auth_header_present"] is True  # Basic auth header present; never print its value
    assert captured["body"] == expected
    assert len(lines) == 2


def test_residential_flag_added_to_to_address():
    expected = _without_source(_fixture("easypost_request_residential.json"))
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return _json_response(200, _fixture("easypost_rates_response.json"))

    ctx = _ctx(httpx.MockTransport(handler))
    EasyPostProvider().parcel_rates(ctx, _lane(residential=True), _pkg())

    assert captured["body"] == expected


# --- normalisation -------------------------------------------------------------


def test_normalisation_carrier_amount_transit_rate_kind():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_response.json"))

    ctx = _ctx(httpx.MockTransport(handler))
    lines = EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())

    priority = next(line for line in lines if line.service_code == "Priority")
    assert priority.carrier == "USPS"
    assert priority.service_name == "USPS Priority"
    assert priority.amount_cents == 1101
    assert priority.currency == "USD"
    assert priority.transit_days == 2
    assert priority.rate_kind == "account"
    assert priority.package_ref == "c1"
    # list_rate == rate but retail_rate differs -> still noted (see the
    # dedicated test_list_retail_only_differ_by_retail_still_notes below).
    assert priority.notes == ["List $11.01 / Retail $15.40"]

    ground = next(line for line in lines if line.service_code == "GroundAdvantage")
    assert ground.amount_cents == 820
    assert ground.notes == ["List $9.74 / Retail $13.85"]


def test_list_retail_only_differ_by_retail_still_notes():
    # Priority: rate 11.01 == list 11.01, but retail 15.40 differs -> still noted.
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_response.json"))

    ctx = _ctx(httpx.MockTransport(handler))
    lines = EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    priority = next(line for line in lines if line.service_code == "Priority")
    assert priority.notes == ["List $11.01 / Retail $15.40"]


def test_cents_rounding_sub_cent_string():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_subcent.json"))

    ctx = _ctx(httpx.MockTransport(handler))
    lines = EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert lines[0].amount_cents == 268  # Decimal('2.675') * 100 -> half-up -> 268


def test_numeric_price_fixture_proves_decode_json_path():
    """EasyPost always quotes `rate` as a string; this fixture sends a raw
    JSON number instead. If the adapter ever called `resp.json()` the
    carrier's `2.675` would arrive as a lossy Python float, and
    `to_cents()` rejects floats outright (TypeError) — so this test fails
    loudly instead of silently if that regression is introduced."""

    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_numeric.json"))

    ctx = _ctx(httpx.MockTransport(handler))
    lines = EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert lines[0].amount_cents == 268


# --- messages[] / no_rates -----------------------------------------------------


def test_zero_rates_with_messages_raises_no_rates():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_messages_only.json"))

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "no_rates"
    assert "FedEx" in exc_info.value.message
    assert "Shipment cannot weigh less than 16oz" in exc_info.value.message


def test_zero_rates_no_messages_raises_no_rates_generic():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, {"rates": [], "messages": []})

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "no_rates"


# --- env mismatch --------------------------------------------------------------


def test_env_mismatch_production_key_but_test_stored():
    def handler(request: httpx.Request) -> httpx.Response:
        body = _fixture("easypost_rates_response.json")
        for rate in body["rates"]:
            rate["mode"] = "production"
        return _json_response(200, body)

    ctx = _ctx(httpx.MockTransport(handler), environment="test")
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "env_mismatch"


def test_env_mismatch_test_key_but_production_stored():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_response.json"))  # mode: "test"

    ctx = _ctx(httpx.MockTransport(handler), environment="production")
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "env_mismatch"


def test_matching_environment_does_not_raise():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_response.json"))  # mode: "test"

    ctx = _ctx(httpx.MockTransport(handler), environment="test")
    lines = EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert len(lines) == 2


# --- error mapping ---------------------------------------------------------------


def test_auth_failed_401():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(401, _without_source(_fixture("easypost_error_401.json")))

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "auth_failed"
    assert exc_info.value.message == "Invalid API key"


def test_invalid_request_422():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(422, _fixture("easypost_error_422.json"))

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "invalid_request"
    assert exc_info.value.message == "Address not found"


def test_rate_limited_429_with_retry_after():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(
            429, _without_source(_fixture("easypost_error_429.json")), headers={"Retry-After": "30"}
        )

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "rate_limited"
    assert exc_info.value.retry_after_s == 30


def test_rate_limited_429_without_retry_after_header():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(429, _without_source(_fixture("easypost_error_429.json")))

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "rate_limited"
    assert exc_info.value.retry_after_s is None


def test_carrier_unavailable_500():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(500, _without_source(_fixture("easypost_error_500.json")))

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "carrier_unavailable"


def test_carrier_unavailable_connect_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "carrier_unavailable"


def test_carrier_unavailable_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("boom")

    ctx = _ctx(httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert exc_info.value.code == "carrier_unavailable"


# --- test_connection -------------------------------------------------------------


def test_connection_ok_lists_carrier_names():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/v2/carrier_accounts"
        return _json_response(200, _fixture("easypost_carrier_accounts.json"))

    ctx = _ctx(httpx.MockTransport(handler), environment="production")
    message = EasyPostProvider().test_connection(ctx)
    assert message == "EasyPost OK: 2 carrier accounts (USPS, UPS)"


def test_connection_auth_failed():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(403, _without_source(_fixture("easypost_error_401.json")))

    ctx = _ctx(httpx.MockTransport(handler), environment="production")
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().test_connection(ctx)
    assert exc_info.value.code == "auth_failed"


# --- test_connection: test-key environment (R21) --------------------------------


def test_connection_test_key_posts_minimal_rates_request():
    expected = _without_source(_fixture("easypost_test_connection_request.json"))
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return _json_response(200, {"rates": [], "messages": []})

    ctx = _ctx(httpx.MockTransport(handler), environment="test")
    message = EasyPostProvider().test_connection(ctx)

    assert captured["method"] == "POST"
    assert captured["path"] == "/beta/rates"
    assert captured["body"] == expected
    assert message == "EasyPost OK (test key)"


def test_connection_test_key_ok_even_with_zero_rates():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, {"rates": [], "messages": []})

    ctx = _ctx(httpx.MockTransport(handler), environment="test")
    message = EasyPostProvider().test_connection(ctx)
    assert message == "EasyPost OK (test key)"


def test_connection_test_key_ok_with_actual_rates_too():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_response.json"))

    ctx = _ctx(httpx.MockTransport(handler), environment="test")
    message = EasyPostProvider().test_connection(ctx)
    assert message == "EasyPost OK (test key)"


def test_connection_test_key_auth_failed_mapped_as_usual():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(401, _without_source(_fixture("easypost_error_401.json")))

    ctx = _ctx(httpx.MockTransport(handler), environment="test")
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().test_connection(ctx)
    assert exc_info.value.code == "auth_failed"
    assert exc_info.value.message == "Invalid API key"


def test_connection_test_key_rate_limited_mapped_as_usual():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(
            429, _without_source(_fixture("easypost_error_429.json")), headers={"Retry-After": "30"}
        )

    ctx = _ctx(httpx.MockTransport(handler), environment="test")
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().test_connection(ctx)
    assert exc_info.value.code == "rate_limited"
    assert exc_info.value.retry_after_s == 30


def test_connection_test_key_carrier_unavailable_mapped_as_usual():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(500, _without_source(_fixture("easypost_error_500.json")))

    ctx = _ctx(httpx.MockTransport(handler), environment="test")
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().test_connection(ctx)
    assert exc_info.value.code == "carrier_unavailable"


# --- end-to-end via the engine --------------------------------------------------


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
        actual_lb=26.46,
        actual_lb_up=27,
        dim_lb=None,
        billable_lb=27,
        flags=[],
        notes=[],
    )
    return ByCarrier(fedex=est, ups=est, usps=est)


def test_engine_run_parcel_wiring_through_easypost():
    def handler(request: httpx.Request) -> httpx.Response:
        return _json_response(200, _fixture("easypost_rates_response.json"))

    req = QuoteParcelRequest(
        schema_version=1,
        tool="case",
        lane=_lane(),
        packages=[_pkg()],
        providers=["easypost"],
        hazmat=False,
    )
    store = _DictStore({"easypost": _cred()})
    result = engine.run_parcel(
        "local",
        store,
        req,
        infos={"easypost": PROVIDERS["easypost"]},
        estimate_package=lambda pkg: _by_carrier(),
        transports={"easypost": httpx.MockTransport(handler)},
    )

    assert result.errors == []
    [package] = result.packages
    assert len(package.lines) == 2
    assert all(line.provider == "easypost" for line in package.lines)
    assert all(line.environment == "test" for line in package.lines)
    assert package.cheapest is not None


# --- R25: a carrier echoing the request/credential back must never leak ----


_ECHO_SECRET = "EZTK_super_secret_api_key_1234567890"


def _echo_ctx(status_code: int, environment: str = "test") -> CallContext:
    """A `MockTransport` that echoes the request's own Authorization header
    and body back into the error envelope -- the review's C1 repro,
    re-run against the real adapter instead of a hand-written clean
    message."""

    def handler(request: httpx.Request) -> httpx.Response:
        auth_header = request.headers.get("authorization", "")
        body_text = request.content.decode("utf-8", errors="replace")
        message = f"invalid credentials: {auth_header}; body: {body_text}"
        return _json_response(status_code, {"error": {"message": message}})

    client = make_client(PROVIDERS["easypost"], environment, transport=httpx.MockTransport(handler))
    return CallContext(
        client=client, cred=_cred(environment, api_key=_ECHO_SECRET), org_id="local", tokens=TokenCache()
    )


@pytest.mark.parametrize("status_code", [400, 401, 500])
def test_parcel_rates_echoed_auth_header_never_leaks_secret(status_code):
    ctx = _echo_ctx(status_code)
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().parcel_rates(ctx, _lane(), _pkg())
    assert _ECHO_SECRET not in exc_info.value.message
    assert "[redacted]" in exc_info.value.message


@pytest.mark.parametrize("status_code", [400, 401, 500])
def test_test_connection_echoed_auth_header_never_leaks_secret_test_env(status_code):
    ctx = _echo_ctx(status_code, environment="test")
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().test_connection(ctx)
    assert _ECHO_SECRET not in exc_info.value.message


@pytest.mark.parametrize("status_code", [400, 401, 500])
def test_test_connection_echoed_auth_header_never_leaks_secret_production_env(status_code):
    ctx = _echo_ctx(status_code, environment="production")
    with pytest.raises(ProviderError) as exc_info:
        EasyPostProvider().test_connection(ctx)
    assert _ECHO_SECRET not in exc_info.value.message
