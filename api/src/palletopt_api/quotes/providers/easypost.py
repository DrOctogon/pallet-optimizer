"""EasyPost parcel-rate adapter (spec §3.1, §4.2; provider-guide; research 6).

Rate-only quotes via `POST /beta/rates` (stateless — no `Shipment` is ever
created, so nothing is bought, D1). HTTP Basic auth: the API key as the
username, empty password.
Source: https://docs.easypost.com/docs/authentication,
https://docs.easypost.com/docs/shipments/rates

Units (C1): dimensions are whole inches (`inch_up`); weight is converted
from kg to ounces exactly (via `Decimal`, never float) and rounded UP to
0.1 oz (`ROUND_CEILING`). EasyPost's own examples send these as quoted
decimal-string text (e.g. `"length": "20.2"`, `"weight": "65.0"`), so the
adapter sends literal text too, matching the Decimal-everywhere money
rule (C8).
Source: https://docs.easypost.com/guides/getting-started,
https://docs.easypost.com/docs/shipments/rates

Addresses are ZIP + `country: "US"` only, plus `residential` on
`to_address` when the lane says so (per the Task 9 brief). The docs show
only full name/street/city/state/zip address examples for `/beta/rates`;
a ZIP-only call and the exact `residential` field semantics on `Address`
are **not shown verbatim** on the pages read in this pass — marked
doc-derived in the fixtures and in `task-9-report.md`, pending the live
EasyPost test-key check (G-LIVE).

Environment check (spec §3.1): each returned `Rate.mode` is `"test"` or
`"production"` (confirmed, same Rate-object source above). When rates
come back, their `mode` must agree with the stored credential's
`environment`, or `env_mismatch` is raised. This reads the API's own
per-response signal rather than parsing the raw key's `EZTK`/`EZAK`
prefix — that prefix convention is corroborated by several third-party
EasyPost-integration docs but was not found verbatim on a
docs.easypost.com page in this pass (see the task report).

Errors: the `{"error": {"code", "message", "errors": [...]}}` envelope
and the 400/401/402/403/404/405/422/429/500/503 status list are
confirmed. Per-carrier rating failures ride in the `messages[]` array on
the rates response, each `{"carrier", "carrier_account_id", "type",
"message"}` — confirmed verbatim, used here to build the `no_rates`
message when `rates` comes back empty.
Source: https://docs.easypost.com/docs/errors,
https://docs.easypost.com/docs/shipments/messages

`test_connection` (R21, controller ruling after task 9): `GET
/v2/carrier_accounts` is documented as **Production-key only**
(https://docs.easypost.com/docs/carrier-accounts), so it is only used
when the stored credential's `environment` is `"production"` ->
`"EasyPost OK: N carrier accounts (...)"`. For a `"test"`-environment
credential it instead makes one minimal, stateless `POST /beta/rates`
call (93101 -> 10001, a 10x10x10 in / 16 oz parcel) and returns
`"EasyPost OK (test key)"` on any HTTP 200 -- even if `rates` comes
back empty, since the point is only to prove the key authenticates.
Errors from that call are mapped through the same `_raise_for_status`
path as `parcel_rates` (auth_failed/invalid_request/rate_limited/
carrier_unavailable).
"""

from __future__ import annotations

from decimal import ROUND_CEILING, Decimal

import httpx
from palletopt_solver.shipping.units import KG_PER_LB, inch_up

from .. import http as quote_http
from ..errors import ProviderError
from ..models import Lane, ParcelPackageIn, RateLine
from ..types import StoredCredential
from .base import CallContext

_RATES_PATH = "/beta/rates"
_CARRIER_ACCOUNTS_PATH = "/v2/carrier_accounts"
_OZ_STEP = Decimal("0.1")
_NO_RATES_FALLBACK = "EasyPost returned no rates for this lane."

# R21: the minimal probe `test_connection` sends for a "test"-environment
# credential (`/v2/carrier_accounts` is Production-key only). 93101 -> 10001,
# a 10x10x10 in / 16 oz parcel -- just enough to prove the key authenticates.
_TEST_CONNECTION_BODY: dict = {
    "shipment": {
        "to_address": {"zip": "10001", "country": "US"},
        "from_address": {"zip": "93101", "country": "US"},
        "parcel": {"length": "10", "width": "10", "height": "10", "weight": "16.0"},
    }
}


def _oz_up(weight_kg: float) -> Decimal:
    """Kilograms -> ounces, rounded UP to 0.1 oz (C1), via `Decimal`
    end-to-end so the conversion never touches binary-float rounding."""
    lb_exact = Decimal(str(weight_kg)) / Decimal(str(KG_PER_LB))
    oz_exact = lb_exact * 16
    return oz_exact.quantize(_OZ_STEP, rounding=ROUND_CEILING)


def _address(zip_code: str, *, residential: bool = False) -> dict:
    addr: dict[str, object] = {"zip": zip_code, "country": "US"}
    if residential:
        addr["residential"] = True
    return addr


def _parcel_body(pkg: ParcelPackageIn) -> dict:
    return {
        "length": str(inch_up(pkg.length_mm)),
        "width": str(inch_up(pkg.width_mm)),
        "height": str(inch_up(pkg.height_mm)),
        "weight": str(_oz_up(pkg.weight_kg)),
    }


def _build_body(lane: Lane, pkg: ParcelPackageIn) -> dict:
    return {
        "shipment": {
            "to_address": _address(lane.to_zip, residential=lane.residential),
            "from_address": _address(lane.from_zip),
            "parcel": _parcel_body(pkg),
        }
    }


def _error_message(resp: httpx.Response, cred: StoredCredential) -> str:
    try:
        data = quote_http.decode_json(resp)
    except Exception:  # noqa: BLE001 - any malformed/non-JSON error body falls back
        return f"EasyPost returned HTTP {resp.status_code}"
    err = data.get("error") if isinstance(data, dict) else None
    if isinstance(err, dict) and err.get("message"):
        return quote_http.redact_secrets(str(err["message"]), cred)
    return f"EasyPost returned HTTP {resp.status_code}"


def _retry_after_s(resp: httpx.Response) -> int | None:
    value = resp.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _raise_for_status(resp: httpx.Response, cred: StoredCredential) -> None:
    if resp.status_code < 400:
        return
    message = _error_message(resp, cred)
    if resp.status_code in (401, 403):
        raise ProviderError("auth_failed", message, http_status=resp.status_code)
    if resp.status_code == 429:
        raise ProviderError("rate_limited", message, http_status=429, retry_after_s=_retry_after_s(resp))
    if resp.status_code in (400, 422):
        raise ProviderError("invalid_request", message, http_status=resp.status_code)
    raise ProviderError("carrier_unavailable", message, http_status=resp.status_code)


def _request(ctx: CallContext, method: str, path: str, **kwargs: object) -> httpx.Response:
    auth = (ctx.cred.fields["api_key"], "")
    try:
        resp = ctx.client.request(method, path, auth=auth, **kwargs)
    except httpx.TimeoutException as exc:
        raise ProviderError("carrier_unavailable", "EasyPost request timed out") from exc
    except httpx.HTTPError as exc:
        raise ProviderError("carrier_unavailable", "could not reach EasyPost") from exc
    _raise_for_status(resp, ctx.cred)
    return resp


def _messages_note(messages: object, cred: StoredCredential) -> str:
    if not isinstance(messages, list) or not messages:
        return _NO_RATES_FALLBACK
    parts = []
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        carrier = msg.get("carrier", "carrier")
        text = msg.get("message", "")
        parts.append(f"{carrier}: {text}")
    note = "; ".join(parts) if parts else _NO_RATES_FALLBACK
    return quote_http.redact_secrets(note, cred)


def _money_note(list_amount: object, retail_amount: object, amount_cents: int) -> str | None:
    if list_amount is None and retail_amount is None:
        return None
    list_cents = quote_http.to_cents(list_amount) if list_amount is not None else None
    retail_cents = quote_http.to_cents(retail_amount) if retail_amount is not None else None
    if list_cents == amount_cents and retail_cents == amount_cents:
        return None
    list_str = f"${Decimal(list_cents) / 100:.2f}" if list_cents is not None else "?"
    retail_str = f"${Decimal(retail_cents) / 100:.2f}" if retail_cents is not None else "?"
    return f"List {list_str} / Retail {retail_str}"


def _rate_to_line(rate: dict, pkg_ref: str, environment: str) -> RateLine:
    carrier = str(rate.get("carrier", ""))
    service = str(rate.get("service", ""))
    amount_cents = quote_http.to_cents(rate["rate"])
    notes: list[str] = []
    note = _money_note(rate.get("list_rate"), rate.get("retail_rate"), amount_cents)
    if note:
        notes.append(note)
    return RateLine(
        provider="easypost",
        carrier=carrier,
        service_code=service,
        service_name=f"{carrier} {service}".strip(),
        amount_cents=amount_cents,
        currency=str(rate.get("currency", "USD")),
        transit_days=rate.get("delivery_days"),
        delivery_date=rate.get("delivery_date"),
        rate_kind="account",
        environment=environment,  # the engine re-stamps this from the credential anyway
        package_ref=pkg_ref,
        notes=notes,
    )


class EasyPostProvider:
    """EasyPost parcel adapter (`ParcelProvider`, spec §4.1)."""

    name = "easypost"

    def parcel_rates(self, ctx: CallContext, lane: Lane, pkg: ParcelPackageIn) -> list[RateLine]:
        body = _build_body(lane, pkg)
        resp = _request(ctx, "POST", _RATES_PATH, json=body)
        data = quote_http.decode_json(resp)
        raw_rates = data.get("rates") if isinstance(data, dict) else None
        rates = [r for r in raw_rates if isinstance(r, dict)] if isinstance(raw_rates, list) else []
        if not rates:
            messages = data.get("messages") if isinstance(data, dict) else None
            raise ProviderError("no_rates", _messages_note(messages, ctx.cred))
        modes = {rate["mode"] for rate in rates if rate.get("mode")}
        if modes and ctx.cred.environment not in modes:
            reported = next(iter(sorted(modes)))
            raise ProviderError(
                "env_mismatch",
                f"EasyPost key is in '{reported}' mode but the stored environment is "
                f"'{ctx.cred.environment}'.",
            )
        return [_rate_to_line(rate, pkg.ref, ctx.cred.environment) for rate in rates]

    def test_connection(self, ctx: CallContext) -> str:
        if ctx.cred.environment == "test":
            # /v2/carrier_accounts is Production-key only (R21); for a test
            # key, a 200 from one minimal /beta/rates call is the connection
            # check -- the rates array content doesn't matter here.
            _request(ctx, "POST", _RATES_PATH, json=_TEST_CONNECTION_BODY)
            return "EasyPost OK (test key)"
        resp = _request(ctx, "GET", _CARRIER_ACCOUNTS_PATH)
        raw = quote_http.decode_json(resp)
        accounts = [a for a in raw if isinstance(a, dict)] if isinstance(raw, list) else []
        names = [str(a.get("readable") or a.get("type") or "carrier") for a in accounts]
        return f"EasyPost OK: {len(accounts)} carrier accounts ({', '.join(names)})"
