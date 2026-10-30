"""FedEx parcel Rate API adapter (spec §3.1, §3.1a G-FP, §4.2, §4.4).

**Parcel only.** `ltl_rates`/`ftl_rates` always raise
`ProviderError("provider_not_available", ...)`: FedEx Freight LTL is gate
G-FX (the request/response schema is visible only to a logged-in FedEx
developer — see `docs/research/shipping-quotes/7-freight-contracts.md`),
and FTL isn't a FedEx product at all.

**Confirmed from the vendor docs**
(`docs/research/shipping-quotes/6-parcel-contracts.md` §3 FedEx,
https://developer.fedex.com/api/en-us/catalog/authorization/v1/docs.html,
https://developer.fedex.com/api/en-us/catalog/rate/v1/docs.html):
- OAuth `POST /oauth/token`, form body `grant_type=client_credentials&client_id=...&client_secret=...`,
  response `{access_token, token_type, expires_in, scope}`.
- `POST /rate/v1/rates/quotes`: `accountNumber.value`;
  `requestedShipment.{shipper,recipient}.address.{postalCode,countryCode,city,stateOrProvinceCode,residential}`;
  `requestedShipment.rateRequestType` (`["ACCOUNT","LIST"]`); `requestedShipment.pickupType`;
  `requestedShipment.requestedPackageLineItems[].{weight.{units,value},dimensions.{length,width,height,units}}`;
  `requestedShipment.shipDateStamp`.
- Response: `output.rateReplyDetails[].{serviceType,serviceName,ratedShipmentDetails[]}`;
  `ratedShipmentDetails[].{rateType ("ACCOUNT"/"LIST"/...), totalNetCharge, totalNetFedExCharge}`.

**Unconfirmed, parsed defensively (never guessed into a wrong value; absent ->
simply omitted)** — doc-derived fixtures carry `"_source"`:
- per-charge `currency` field name (defaults to `"USD"`, matching the research
  doc's normalisation note that the request's `preferredCurrency` governs);
- `commit.transitDays` / `commit.dateDetail.deliveryDate` for transit/delivery
  (plausible REST-casing guesses; FedEx's own docs only narrate this
  narratively for Ground/Home Delivery responses, no verbatim field names);
- `ratedShipmentDetails[].shipmentRateDetail.surCharges[]` (`{description|type,
  amount}`) for itemised surcharges, per the controller's task brief; not
  independently confirmed on an official FedEx page;
- the `errors[].{code,message}` envelope shape (FedEx's general REST error
  convention; not shown verbatim for this endpoint in the pages read).

**G-FP** (spec §3.1a): every doc example sends full street/city/state
addresses; whether ZIP + country alone is accepted is unconfirmed. This
adapter sends ZIP-only by default and adds `city`/`stateOrProvinceCode`
only when the lane carries `from_city`/`from_state`/`to_city`/`to_state`
(spec §3.1a's optional lane fields). A FedEx validation error whose code or
message mentions city, state or postal code is reported as
`invalid_request` "FedEx needs city and state for this lane" so the UI can
prompt for those optional fields. The first real sandbox call (gate G-FP)
settles this either way.
"""

from __future__ import annotations

from decimal import ROUND_CEILING, Decimal
from typing import Any

import httpx
from palletopt_solver.shipping.units import KG_PER_LB, inch_up

from .. import http as quote_http
from ..errors import ProviderError
from ..models import FreightHandlingUnitIn, FreightLane, Lane, ParcelPackageIn, RateLine
from ..types import StoredCredential
from .base import CallContext

_PICKUP_TYPE = "DROPOFF_AT_FEDEX_LOCATION"
_LTL_GATE_MESSAGE = "FedEx Freight: available after connection setup"
_CITY_STATE_MESSAGE = "FedEx needs city and state for this lane"


def _lb_up_tenth(weight_kg: float) -> Decimal:
    """Exact kg->lb conversion (Decimal throughout, never float), rounded
    UP to 0.1 lb (provider-guide C1/C8): `12 kg -> 26.5 lb`."""
    kg = Decimal(str(weight_kg))
    exact = kg / Decimal(str(KG_PER_LB))
    return exact.quantize(Decimal("0.1"), rounding=ROUND_CEILING)


def _dims_in(pkg: ParcelPackageIn) -> tuple[int, int, int]:
    return inch_up(pkg.length_mm), inch_up(pkg.width_mm), inch_up(pkg.height_mm)


def _address(
    zip_code: str, city: str | None, state: str | None, *, residential: bool = False
) -> dict[str, Any]:
    address: dict[str, Any] = {"postalCode": zip_code, "countryCode": "US"}
    if city:
        address["city"] = city
    if state:
        address["stateOrProvinceCode"] = state
    if residential:
        address["residential"] = True
    return address


def _format_cents(amount_cents: int) -> str:
    return f"{amount_cents / 100:.2f}"


def _is_city_state_error(code: str, message: str) -> bool:
    haystack = f"{code} {message}".upper()
    return "CITY" in haystack or "STATE" in haystack or "POSTAL" in haystack


def _error_body_detail(resp: httpx.Response) -> tuple[str, str] | None:
    try:
        body = quote_http.decode_json(resp)
    except (ValueError, AttributeError, TypeError):
        return None
    if not isinstance(body, dict):
        return None
    errors = body.get("errors") or []
    if not errors or not isinstance(errors[0], dict):
        return None
    first = errors[0]
    return str(first.get("code", "")), str(first.get("message", ""))


def _classify_http_error(resp: httpx.Response, cred: StoredCredential) -> ProviderError:
    status = resp.status_code
    message = f"FedEx request failed (HTTP {status})"
    detail = _error_body_detail(resp)
    if detail is not None:
        code, detail_message = detail
        if detail_message:
            message = detail_message
        if _is_city_state_error(code, detail_message):
            return ProviderError("invalid_request", _CITY_STATE_MESSAGE, http_status=status)
    message = quote_http.redact_secrets(message, cred)
    if status in (401, 403):
        return ProviderError("auth_failed", message, http_status=status)
    if status == 429:
        retry_after = resp.headers.get("Retry-After")
        retry_after_s = int(retry_after) if retry_after and retry_after.isdigit() else None
        return ProviderError("rate_limited", message, http_status=status, retry_after_s=retry_after_s)
    if status in (400, 422):
        return ProviderError("invalid_request", message, http_status=status)
    if status >= 500:
        return ProviderError("carrier_unavailable", message, http_status=status)
    return ProviderError("carrier_error", message, http_status=status)


def _request_error_to_provider_error(exc: httpx.HTTPError) -> ProviderError:
    if isinstance(exc, (httpx.ConnectError, httpx.TimeoutException)):
        return ProviderError("carrier_unavailable", "FedEx connection failed")
    return ProviderError("carrier_error", "FedEx request raised an unexpected error")


def _extract_transit(detail: dict) -> tuple[int | None, str | None]:
    """Transit days / delivery date, read only from the *doc-derived*
    `commit` field names — tolerant of absence (unconfirmed, see module
    docstring)."""
    commit = detail.get("commit")
    transit_days: int | None = None
    delivery_date: str | None = None
    if isinstance(commit, dict):
        days = commit.get("transitDays")
        if isinstance(days, int):
            transit_days = days
        date_detail = commit.get("dateDetail")
        if isinstance(date_detail, dict):
            found = date_detail.get("deliveryDate")
            if isinstance(found, str):
                delivery_date = found
    return transit_days, delivery_date


def _surcharge_notes(account_detail: dict, cred: StoredCredential) -> list[str]:
    """`shipmentRateDetail.surCharges[]` (doc-derived; see module
    docstring) -> `"<description> $x.xx"` notes."""
    shipment_detail = account_detail.get("shipmentRateDetail")
    if not isinstance(shipment_detail, dict):
        return []
    surcharges = shipment_detail.get("surCharges")
    if not isinstance(surcharges, list):
        return []
    notes: list[str] = []
    for surcharge in surcharges:
        if not isinstance(surcharge, dict):
            continue
        label = surcharge.get("description") or surcharge.get("type")
        amount = surcharge.get("amount")
        if label is None or amount is None:
            continue
        note = f"{label} ${_format_cents(quote_http.to_cents(amount))}"
        notes.append(quote_http.redact_secrets(note, cred))
    return notes


def _pick_rated_detail(rated_list: list[dict], rate_type: str) -> dict | None:
    for rated in rated_list:
        if isinstance(rated, dict) and rated.get("rateType") == rate_type:
            return rated
    return None


def _charge_amount(rated_detail: dict) -> Any:
    return rated_detail.get("totalNetCharge", rated_detail.get("totalNetFedExCharge"))


def _rate_lines_from_response(
    body: dict, pkg_ref: str, environment: str, cred: StoredCredential
) -> list[RateLine]:
    output = body.get("output") if isinstance(body, dict) else None
    reply_details = output.get("rateReplyDetails") if isinstance(output, dict) else None
    if not isinstance(reply_details, list):
        return []
    lines: list[RateLine] = []
    for detail in reply_details:
        if not isinstance(detail, dict):
            continue
        rated_list = detail.get("ratedShipmentDetails")
        if not isinstance(rated_list, list) or not rated_list:
            continue
        account_detail = _pick_rated_detail(rated_list, "ACCOUNT")
        if account_detail is None:
            account_detail = next((r for r in rated_list if isinstance(r, dict)), None)
        if account_detail is None:
            continue
        amount = _charge_amount(account_detail)
        if amount is None:
            continue
        currency = account_detail.get("currency") or "USD"
        notes = _surcharge_notes(account_detail, cred)
        list_detail = _pick_rated_detail(rated_list, "LIST")
        if list_detail is not None:
            list_amount = _charge_amount(list_detail)
            if list_amount is not None:
                notes.append(f"List ${_format_cents(quote_http.to_cents(list_amount))}")
        transit_days, delivery_date = _extract_transit(detail)
        service_type = detail.get("serviceType", "")
        lines.append(
            RateLine(
                provider="fedex",
                carrier="FedEx",
                service_code=service_type,
                service_name=detail.get("serviceName") or service_type,
                amount_cents=quote_http.to_cents(amount),
                currency=currency,
                transit_days=transit_days,
                delivery_date=delivery_date,
                rate_kind="account",
                environment=environment,
                package_ref=pkg_ref,
                notes=notes,
            )
        )
    return lines


class FedExProvider:
    """FedEx parcel adapter: OAuth client-credentials + `/rate/v1/rates/quotes`."""

    name = "fedex"

    def _fetch_token(self, ctx: CallContext) -> tuple[str, int]:
        try:
            resp = ctx.client.post(
                "/oauth/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": ctx.cred.fields["client_id"],
                    "client_secret": ctx.cred.fields["client_secret"],
                },
            )
        except httpx.HTTPError as exc:
            raise _request_error_to_provider_error(exc) from exc
        if resp.status_code != 200:
            raise _classify_http_error(resp, ctx.cred)
        data = quote_http.decode_json(resp)
        token = data["access_token"]
        expires_in = int(data.get("expires_in", 3600))
        return token, expires_in

    def _build_body(self, lane: Lane, pkg: ParcelPackageIn, account_number: str) -> dict[str, Any]:
        length_in, width_in, height_in = _dims_in(pkg)
        weight_lb = _lb_up_tenth(pkg.weight_kg)
        shipper_address = _address(lane.from_zip, lane.from_city, lane.from_state)
        recipient_address = _address(lane.to_zip, lane.to_city, lane.to_state, residential=lane.residential)
        requested_shipment: dict[str, Any] = {
            "shipper": {"address": shipper_address},
            "recipient": {"address": recipient_address},
            "pickupType": _PICKUP_TYPE,
            "rateRequestType": ["ACCOUNT", "LIST"],
            "requestedPackageLineItems": [
                {
                    "weight": {"units": "LB", "value": float(weight_lb)},
                    "dimensions": {
                        "length": length_in,
                        "width": width_in,
                        "height": height_in,
                        "units": "IN",
                    },
                }
            ],
        }
        if lane.ship_date is not None:
            requested_shipment["shipDateStamp"] = lane.ship_date.isoformat()
        return {
            "accountNumber": {"value": account_number},
            "requestedShipment": requested_shipment,
        }

    def parcel_rates(self, ctx: CallContext, lane: Lane, pkg: ParcelPackageIn) -> list[RateLine]:
        account_number = ctx.cred.fields["account_number"]
        body = self._build_body(lane, pkg, account_number)

        def fetch() -> tuple[str, int]:
            return self._fetch_token(ctx)

        def call(token: str) -> list[RateLine]:
            try:
                resp = ctx.client.post(
                    "/rate/v1/rates/quotes",
                    json=body,
                    headers={"Authorization": f"Bearer {token}"},
                )
            except httpx.HTTPError as exc:
                raise _request_error_to_provider_error(exc) from exc
            if resp.status_code != 200:
                raise _classify_http_error(resp, ctx.cred)
            decoded = quote_http.decode_json(resp)
            lines = _rate_lines_from_response(decoded, pkg.ref, ctx.cred.environment, ctx.cred)
            if not lines:
                raise ProviderError("no_rates", "FedEx returned no services for this package")
            return lines

        return quote_http.call_with_refresh(
            ctx.tokens, ctx.org_id, self.name, ctx.cred.environment, fetch, call
        )

    def ltl_rates(
        self, ctx: CallContext, lane: FreightLane, units: list[FreightHandlingUnitIn]
    ) -> list[RateLine]:
        raise ProviderError("provider_not_available", _LTL_GATE_MESSAGE)

    def ftl_rates(
        self, ctx: CallContext, lane: FreightLane, units: list[FreightHandlingUnitIn]
    ) -> list[RateLine]:
        raise ProviderError("provider_not_available", _LTL_GATE_MESSAGE)

    def test_connection(self, ctx: CallContext) -> str:
        def fetch() -> tuple[str, int]:
            return self._fetch_token(ctx)

        ctx.tokens.get(ctx.org_id, self.name, ctx.cred.environment, fetch)
        message = "FedEx OK"
        if ctx.cred.fields.get("freight_account_number"):
            message += "; LTL check after FedEx Freight setup"
        return message
