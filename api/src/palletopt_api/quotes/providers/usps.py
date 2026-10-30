"""USPS Domestic Prices v3 parcel-rate adapter (spec §3.1, §3.1a, §4.2, §4.4).

**Confirmed from the official OpenAPI specs** (downloaded and committed
verbatim as `docs/research/shipping-quotes/usps-prices-v3.yaml` and
`usps-oauth-v3.yaml`; every field name below is read from one of them, not
guessed):

- OAuth `POST /oauth2/v3/token`, JSON body
  `{grant_type: "client_credentials", client_id, client_secret}` ->
  `{access_token, token_type, expires_in, ...}` (`usps-oauth-v3.yaml`,
  `#/paths/~1token/post`).
- `POST /total-rates/search` (`usps-prices-v3.yaml`,
  `#/paths/~1total-rates~1search`) is the "all eligible mail classes in one
  call" endpoint (its own description: *"If all mail classes are needed,
  please use the /total-rates/search endpoint"*). Its request schema
  (`TotalRatesQuery` -> `RateListQuery`) only *requires*
  `originZIPCode`, `destinationZIPCode`, `weight`, `length`, `width`,
  `height` — unlike `/base-rates/search`'s `BaseRatesQuery`, it does NOT
  require `processingCategory`, `rateIndicator` or
  `destinationEntryFacilityType` (the API works those out itself), and it
  accepts `mailClasses: [...]` (an array, `MailClassesOutboundOnly`) so one
  call can ask for every mail class this adapter quotes. **One call per
  package** (not one per mail class) — `mailClasses` carries all three:
  `USPS_GROUND_ADVANTAGE`, `PRIORITY_MAIL`, `PRIORITY_MAIL_EXPRESS`.
- Response `TotalRatesQueryResult.rateOptions[]`, each with `rates[]`
  (`RateDetails`: `SKU`, `description`, `priceType`, `price`, `weight`,
  `dimWeight`, `fees[].{name,SKU,price}`, `warnings[].warningDescription`,
  `mailClass`, `productName`) and `totalBasePrice` / `totalPrice` (the
  rate's own price plus any itemised fees for that option).
- `priceType` enum is `RETAIL | COMMERCIAL | CONTRACT | NSA`; per the
  `PriceType` schema's own notes, `COMMERCIAL` is a *published* price type
  that doesn't require an account (`CONTRACT` is the one that needs
  `accountType`/`accountNumber`, and silently falls back to `COMMERCIAL`
  when they're omitted). This adapter has no account-number field (`usps`
  in `quotes/types.py` only stores `client_id`/`client_secret`), so it
  always requests `COMMERCIAL` first.
- `ErrorMessage` schema (every 4xx/5xx): `{apiVersion, error: {code,
  message, errors: [{status, code, title, detail, source: {parameter,
  example}}]}}`. `429` carries a `Retry-After` header; `401` a
  `WWW-Authenticate` header.
- Hosts: `PROVIDERS["usps"].hosts` holds the onboarding-doc pair
  (`apis-tem.usps.com` / `apis.usps.com`) as the primary `api`/`oauth`
  host and the OpenAPI `servers:` pair (`api-tem.private.usps.com` /
  `api.private.usps.com`) as the single `alternates` entry, per spec
  §3.1a's documented host-naming ambiguity.

**Open question for the first live test (not resolved by the docs, A-I5):**
the `ErrorMessage` schema never shows a verbatim example of the specific
error USPS returns when an account isn't `COMMERCIAL`-eligible — only the
generic shape with an optional `error.errors[].source.parameter` naming the
offending field. This adapter treats a `400` whose `source.parameter`
(case-insensitive) is `"priceType"` as that signal and retries the SAME
call once with `priceType: "RETAIL"` (always available, no account
needed). The fixture for this case is marked `"_source": "doc-derived"`
since the exact `code`/`title`/`detail` wording wasn't shown verbatim.
If the real USPS sandbox never sends this signal for an ineligible
account, this fallback simply never triggers (COMMERCIAL requests return
published commercial rates unconditionally, per the `PriceType` schema
note above) — so this is the safer default even if the specific detection
never fires in practice.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_CEILING, Decimal
from typing import Any

import httpx
from palletopt_solver.shipping.units import KG_PER_LB, sorted_dims_in

from .. import http as quote_http
from ..errors import MAX_CARRIER_MESSAGE, ProviderError
from ..models import Lane, ParcelPackageIn, RateLine
from ..types import PROVIDERS, Hosts, StoredCredential
from .base import CallContext

_TOKEN_PATH = "/oauth2/v3/token"
_TOTAL_RATES_PATH = "/total-rates/search"

# USPS_GROUND_ADVANTAGE, PRIORITY_MAIL and PRIORITY_MAIL_EXPRESS: the three
# mail classes the task brief asks for, requested in ONE /total-rates/search
# call via the `mailClasses` array (usps-prices-v3.yaml `MailClassesOutboundOnly`).
MAIL_CLASSES: tuple[str, ...] = ("USPS_GROUND_ADVANTAGE", "PRIORITY_MAIL", "PRIORITY_MAIL_EXPRESS")

_TENTH = Decimal("0.1")

# R22: USPS only accepts a `mailingDate` up to this many days ahead of today.
_MAILING_WINDOW_DAYS = 7


def _today() -> date:
    """Injectable seam for "today" (R22): tests monkeypatch this module
    attribute rather than `date.today` so the mailingDate clamp is
    deterministic."""
    return date.today()


def _mailing_date(ship_date: date | None) -> tuple[date, bool]:
    """USPS `mailingDate` = min(ship_date or today, today + 7 days) (R22).
    Returns `(mailing_date, was_clamped)` so the caller can add the
    "priced for <date>" note to every line only when clamping happened."""
    today = _today()
    max_date = today + timedelta(days=_MAILING_WINDOW_DAYS)
    requested = ship_date or today
    if requested > max_date:
        return max_date, True
    return requested, False


def _hosts_for(environment: str) -> Hosts:
    return PROVIDERS["usps"].hosts[environment]


def _lb_up_tenth(weight_kg: float) -> Decimal:
    """Exact kg->lb conversion (Decimal throughout, never float), rounded
    UP to 0.1 lb (provider-guide C1/C8): `12 kg -> 26.5 lb`."""
    kg = Decimal(str(weight_kg))
    exact = kg / Decimal(str(KG_PER_LB))
    return exact.quantize(_TENTH, rounding=ROUND_CEILING)


def _dims_in(pkg: ParcelPackageIn) -> tuple[int, int, int]:
    """(length, width, height) in whole inches rounded up, longest first —
    `length` is always the longest dimension per the OpenAPI's `Length`
    schema description."""
    return sorted_dims_in(pkg.length_mm, pkg.width_mm, pkg.height_mm)


def _request_body(lane: Lane, pkg: ParcelPackageIn, price_type: str, mailing_date: date) -> dict[str, Any]:
    length_in, width_in, height_in = _dims_in(pkg)
    weight_lb = _lb_up_tenth(pkg.weight_kg)
    return {
        "originZIPCode": lane.from_zip[:5],
        "destinationZIPCode": lane.to_zip[:5],
        "weight": float(weight_lb),
        "length": length_in,
        "width": width_in,
        "height": height_in,
        "mailClasses": list(MAIL_CLASSES),
        "priceType": price_type,
        "mailingDate": mailing_date.isoformat(),
    }


def _request_with_fallback(
    client: httpx.Client,
    hosts: Hosts,
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[httpx.Response, str | None]:
    """Call `path` on the primary host (relative, via `client`'s base_url).
    On a connection/DNS error or an HTTP 404, retry ONCE against
    `hosts.alternates[0]` as an absolute URL (spec §3.1a; the alternate
    host is allow-listed for this provider+environment in `quotes/http.py`).
    Returns `(response, alternate_host_or_None)` — the alternate host is
    `None` unless the fallback path was actually used, so callers can note
    it on every returned line."""
    primary_resp: httpx.Response | None = None
    needs_fallback = False
    connect_exc: httpx.ConnectError | None = None
    try:
        primary_resp = client.request(method, path, json=json_body, headers=headers)
        needs_fallback = primary_resp.status_code == 404
    except httpx.ConnectError as exc:
        connect_exc = exc
        needs_fallback = True

    if not needs_fallback:
        assert primary_resp is not None
        return primary_resp, None

    if not hosts.alternates:
        if connect_exc is not None:
            raise connect_exc
        assert primary_resp is not None
        return primary_resp, None

    alternate_host = hosts.alternates[0]
    absolute_url = f"https://{alternate_host}{path}"
    retry_resp = client.request(method, absolute_url, json=json_body, headers=headers)
    return retry_resp, alternate_host


def _error_message(resp: httpx.Response, cred: StoredCredential) -> str:
    try:
        data = quote_http.decode_json(resp)
    except (ValueError, TypeError):
        raw = resp.text or "USPS request failed"
        return quote_http.redact_secrets(raw, cred)[:MAX_CARRIER_MESSAGE]
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        detail = error.get("message")
        sub_errors = error.get("errors")
        if isinstance(sub_errors, list) and sub_errors and isinstance(sub_errors[0], dict):
            detail = sub_errors[0].get("detail") or detail
        if detail:
            return quote_http.redact_secrets(str(detail), cred)[:MAX_CARRIER_MESSAGE]
    raw = resp.text or "USPS request failed"
    return quote_http.redact_secrets(raw, cred)[:MAX_CARRIER_MESSAGE]


def _is_price_type_error(resp: httpx.Response) -> bool:
    """True when the documented `ErrorMessage.error.errors[].source.parameter`
    names `priceType` — the closest signal the OpenAPI gives for a
    COMMERCIAL-ineligible account (see module docstring, A-I5)."""
    try:
        data = quote_http.decode_json(resp)
    except (ValueError, TypeError):
        return False
    error = data.get("error") if isinstance(data, dict) else None
    if not isinstance(error, dict):
        return False
    for sub in error.get("errors") or []:
        if not isinstance(sub, dict):
            continue
        source = sub.get("source")
        parameter = source.get("parameter") if isinstance(source, dict) else None
        if isinstance(parameter, str) and parameter.lower() == "pricetype":
            return True
    return False


def _map_error(resp: httpx.Response, cred: StoredCredential) -> ProviderError:
    status = resp.status_code
    message = _error_message(resp, cred)
    if status in (401, 403):
        return ProviderError("auth_failed", message, http_status=status)
    if status == 429:
        retry_after = resp.headers.get("Retry-After")
        retry_after_s = int(retry_after) if retry_after and retry_after.isdigit() else None
        return ProviderError("rate_limited", message, http_status=status, retry_after_s=retry_after_s)
    if status in (400, 422):
        return ProviderError("invalid_request", message, http_status=status)
    if status >= 500 or status == 404:
        return ProviderError("carrier_unavailable", message, http_status=status)
    return ProviderError("carrier_error", message, http_status=status)


def _lines_from_total_rates(
    pkg: ParcelPackageIn,
    data: dict[str, Any],
    price_type: str,
    environment: str,
    fallback_host: str | None,
    cred: StoredCredential,
    mailing_date_note: str | None = None,
) -> list[RateLine]:
    rate_options = data.get("rateOptions") if isinstance(data, dict) else None
    rate_kind = "account" if price_type == "COMMERCIAL" else "retail"
    lines: list[RateLine] = []
    for option in rate_options or []:
        if not isinstance(option, dict):
            continue
        rates = option.get("rates") or []
        if not rates or not isinstance(rates[0], dict):
            continue
        primary = rates[0]
        amount_source = option.get("totalPrice", option.get("totalBasePrice"))
        if amount_source is None:
            continue
        notes: list[str] = []
        for rate in rates:
            if not isinstance(rate, dict):
                continue
            for fee in rate.get("fees") or []:
                if not isinstance(fee, dict) or fee.get("price") is None:
                    continue
                name = fee.get("name", "Fee")
                note = f"{name} ${quote_http.to_cents(fee['price']) / 100:.2f}"
                notes.append(quote_http.redact_secrets(note, cred))
            for warning in rate.get("warnings") or []:
                if isinstance(warning, dict) and warning.get("warningDescription"):
                    notes.append(quote_http.redact_secrets(str(warning["warningDescription"]), cred))
        if fallback_host:
            notes.append(f"USPS host: {fallback_host}")
        if mailing_date_note:
            notes.append(mailing_date_note)
        lines.append(
            RateLine(
                provider="usps",
                carrier="USPS",
                service_code=str(primary.get("SKU") or primary.get("mailClass") or "USPS"),
                service_name=str(
                    primary.get("productName")
                    or primary.get("description")
                    or primary.get("mailClass")
                    or "USPS"
                ),
                amount_cents=quote_http.to_cents(amount_source),
                currency="USD",
                # transit_days: not in Prices v3; the Service Standards API is separate, out of scope here.
                transit_days=None,
                rate_kind=rate_kind,
                environment=environment,
                package_ref=pkg.ref,
                notes=notes,
            )
        )
    if not lines:
        raise ProviderError("no_rates", "USPS returned zero eligible mail classes for this package.")
    return lines


class UspsProvider:
    """USPS Domestic Prices v3 adapter: OAuth client-credentials +
    `/total-rates/search` (one call per package for all 3 mail classes)."""

    name = "usps"

    def _fetch_token(self, ctx: CallContext) -> tuple[str, int]:
        hosts = _hosts_for(ctx.cred.environment)
        body = {
            "grant_type": "client_credentials",
            "client_id": ctx.cred.fields.get("client_id", ""),
            "client_secret": ctx.cred.fields.get("client_secret", ""),
        }
        try:
            resp, _ = _request_with_fallback(ctx.client, hosts, "POST", _TOKEN_PATH, json_body=body)
        except httpx.ConnectError as exc:
            raise ProviderError("carrier_unavailable", "USPS OAuth connection failed") from exc
        if resp.status_code != 200:
            raise _map_error(resp, ctx.cred)
        data = quote_http.decode_json(resp)
        token = data.get("access_token") if isinstance(data, dict) else None
        if not token:
            raise ProviderError("carrier_unavailable", "USPS OAuth response had no access_token.")
        expires_in = int(data.get("expires_in", 3600))
        return str(token), expires_in

    def _total_rates_call(
        self,
        ctx: CallContext,
        token: str,
        lane: Lane,
        pkg: ParcelPackageIn,
        price_type: str,
        mailing_date: date,
    ) -> tuple[httpx.Response, str | None]:
        hosts = _hosts_for(ctx.cred.environment)
        body = _request_body(lane, pkg, price_type, mailing_date)
        headers = {"Authorization": f"Bearer {token}"}
        try:
            return _request_with_fallback(
                ctx.client, hosts, "POST", _TOTAL_RATES_PATH, json_body=body, headers=headers
            )
        except httpx.ConnectError as exc:
            raise ProviderError("carrier_unavailable", "USPS connection failed") from exc

    def parcel_rates(self, ctx: CallContext, lane: Lane, pkg: ParcelPackageIn) -> list[RateLine]:
        mailing_date, was_clamped = _mailing_date(lane.ship_date)
        mailing_date_note = (
            f"USPS priced for {mailing_date.isoformat()} (USPS prices up to 7 days ahead)"
            if was_clamped
            else None
        )

        def fetch() -> tuple[str, int]:
            return self._fetch_token(ctx)

        def call(token: str) -> list[RateLine]:
            resp, fallback_host = self._total_rates_call(ctx, token, lane, pkg, "COMMERCIAL", mailing_date)
            if resp.status_code in (401, 403):
                raise ProviderError(
                    "auth_failed", _error_message(resp, ctx.cred), http_status=resp.status_code
                )
            if resp.status_code == 400 and _is_price_type_error(resp):
                resp2, fallback_host2 = self._total_rates_call(ctx, token, lane, pkg, "RETAIL", mailing_date)
                if resp2.status_code != 200:
                    raise _map_error(resp2, ctx.cred)
                return _lines_from_total_rates(
                    pkg,
                    quote_http.decode_json(resp2),
                    "RETAIL",
                    ctx.cred.environment,
                    fallback_host2 or fallback_host,
                    ctx.cred,
                    mailing_date_note,
                )
            if resp.status_code != 200:
                raise _map_error(resp, ctx.cred)
            return _lines_from_total_rates(
                pkg,
                quote_http.decode_json(resp),
                "COMMERCIAL",
                ctx.cred.environment,
                fallback_host,
                ctx.cred,
                mailing_date_note,
            )

        return quote_http.call_with_refresh(
            ctx.tokens, ctx.org_id, self.name, ctx.cred.environment, fetch, call
        )

    def test_connection(self, ctx: CallContext) -> str:
        def fetch() -> tuple[str, int]:
            return self._fetch_token(ctx)

        ctx.tokens.get(ctx.org_id, self.name, ctx.cred.environment, fetch)
        return "USPS OK"
