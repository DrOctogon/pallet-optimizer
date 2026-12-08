"""`POST /api/quotes/parcel` and `POST /api/quotes/freight` (Phase 6 spec
§4.3, task 7): origin-guarded, geometry estimate always computed via the
real solver, provider calls fanned out through the quote engine
(`quotes/engine.py`), and one `quote_history` row written per successful
(200) call.

The date-window check (ship/pickup date within today..today+30) needs a
clock, which `quotes/models.py` deliberately leaves to the routes (see
its module docstring); `get_today` is the overridable seam for it, same
pattern as `routes_shipping.py`.
"""

import json
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from palletopt_solver.shipping.freight import handling_unit_estimate, shipment_estimate
from palletopt_solver.shipping.models import ByCarrier, HandlingUnitIn, PackageIn
from palletopt_solver.shipping.parcel import parcel_estimate
from palletopt_solver.shipping.rules import current_rules

from . import db
from .quotes import engine
from .quotes import http as quote_http
from .quotes.credentials import FileCredentialStore
from .quotes.models import (
    FreightEstimate,
    FreightHandlingUnitIn,
    ParcelPackageIn,
    QuoteFreightRequest,
    QuoteFreightResult,
    QuoteParcelRequest,
    QuoteParcelResult,
)
from .quotes.security import get_org_id, origin_guard
from .quotes.types import StoredCredential, provider_infos

router = APIRouter(prefix="/api", tags=["quotes"])

MAX_DATE_WINDOW_DAYS = 30


def get_today() -> date:
    return date.today()


def _get_credential_store(request: Request) -> FileCredentialStore:
    """The single `FileCredentialStore` built once in `create_app`
    (R14/A-C1), mirroring `routes_carriers._get_credential_store`."""
    return request.app.state.credential_store


def _date_window_error(loc: list, today: date) -> JSONResponse:
    latest = today + timedelta(days=MAX_DATE_WINDOW_DAYS)
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {
                    "loc": loc,
                    "msg": f"date must be between {today.isoformat()} and {latest.isoformat()}",
                    "type": "value_error",
                }
            ]
        },
    )


def _in_window(value: date, today: date) -> bool:
    return today <= value <= today + timedelta(days=MAX_DATE_WINDOW_DAYS)


def _iso_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _scrub_json_text(text: str, creds: list[StoredCredential]) -> str:
    """R25 defence in depth: scrub every string value in the serialized
    JSON against every credential currently on file for this org, before
    `_write_history` persists it -- independent of whether the adapter
    that produced the text already redacted it. Re-serializes with
    `json.dumps` (still valid JSON; `routes_history.py` only ever
    `json.loads`s it back, never compares raw text)."""
    if not creds:
        return text
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return text

    def _scrub(value):
        if isinstance(value, str):
            scrubbed = value
            for cred in creds:
                scrubbed = quote_http.redact_secrets(scrubbed, cred)
            return scrubbed
        if isinstance(value, dict):
            return {k: _scrub(v) for k, v in value.items()}
        if isinstance(value, list):
            return [_scrub(v) for v in value]
        return value

    return json.dumps(_scrub(data))


def _write_history(
    request: Request,
    org_id: str,
    tool: str,
    kind: str,
    request_json: str,
    response_json: str,
) -> None:
    store = _get_credential_store(request)
    creds = store.list(org_id)
    scrubbed_response_json = _scrub_json_text(response_json, creds)
    with db.connect(request.app.state.db_path) as conn:
        db.insert_quote_history(
            conn,
            {
                "id": str(uuid.uuid4()),
                "org_id": org_id,
                "created_at": _iso_now(),
                "tool": tool,
                "kind": kind,
                "request_json": request_json,
                "response_json": scrubbed_response_json,
            },
        )


def _solver_package_estimate(pkg: ParcelPackageIn, rules) -> ByCarrier:
    solver_pkg = PackageIn(
        ref=pkg.ref,
        length_mm=pkg.length_mm,
        width_mm=pkg.width_mm,
        height_mm=pkg.height_mm,
        weight_kg=pkg.weight_kg,
    )
    return parcel_estimate(solver_pkg, rules).by_carrier


def _solver_freight_estimate(hus: list[FreightHandlingUnitIn], rules) -> FreightEstimate:
    solver_hus = [
        HandlingUnitIn(
            ref=hu.ref,
            length_mm=hu.length_mm,
            width_mm=hu.width_mm,
            height_mm=hu.height_mm,
            weight_kg=hu.weight_kg,
            count=hu.count,
            stackable=hu.stackable,
        )
        for hu in hus
    ]
    return FreightEstimate(
        handling_units=[handling_unit_estimate(hu, rules) for hu in solver_hus],
        shipment=shipment_estimate(solver_hus, rules),
    )


@router.post("/quotes/parcel", dependencies=[Depends(origin_guard)])
def quote_parcel(
    req: QuoteParcelRequest,
    request: Request,
    *,
    org_id: str = Depends(get_org_id),
    today: Annotated[date, Depends(get_today)],
):
    if req.lane.ship_date is not None and not _in_window(req.lane.ship_date, today):
        return _date_window_error(["body", "lane", "ship_date"], today)

    store = _get_credential_store(request)
    infos = provider_infos(request.app.state.quotes_fake)
    rules = current_rules(today)
    transports = getattr(request.app.state, "quote_transports", None)

    try:
        result: QuoteParcelResult = engine.run_parcel(
            org_id,
            store,
            req,
            infos=infos,
            estimate_package=lambda pkg: _solver_package_estimate(pkg, rules),
            transports=transports,
        )
    except engine.QuotesBusy:
        return JSONResponse(status_code=429, content={"error": "quotes_busy"})

    _write_history(request, org_id, req.tool, "parcel", req.model_dump_json(), result.model_dump_json())
    return result


@router.post("/quotes/freight", dependencies=[Depends(origin_guard)])
def quote_freight(
    req: QuoteFreightRequest,
    request: Request,
    *,
    org_id: str = Depends(get_org_id),
    today: Annotated[date, Depends(get_today)],
):
    if not _in_window(req.lane.pickup_date, today):
        return _date_window_error(["body", "lane", "pickup_date"], today)

    store = _get_credential_store(request)
    infos = provider_infos(request.app.state.quotes_fake)
    rules = current_rules(today)
    transports = getattr(request.app.state, "quote_transports", None)

    try:
        result: QuoteFreightResult = engine.run_freight(
            org_id,
            store,
            req,
            infos=infos,
            estimate_freight=lambda hus: _solver_freight_estimate(hus, rules),
            estimate_package=lambda pkg: _solver_package_estimate(pkg, rules),
            transports=transports,
        )
    except engine.QuotesBusy:
        return JSONResponse(status_code=429, content={"error": "quotes_busy"})

    _write_history(request, org_id, req.tool, "freight", req.model_dump_json(), result.model_dump_json())
    return result
