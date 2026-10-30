"""Saved lanes and quote history (Phase 6 spec §6).

Routes: `/api/lanes...` and `/api/quotes/history...`.

`GET /api/lanes` and every `GET /api/quotes/history...` route (including
the CSV export) use the same lenient Origin check as `GET /api/carriers`
(controller ruling R5): a *missing* Origin is allowed (browsers omit it
on a same-origin simple GET), but a *present* `null` or foreign Origin
is still a 403. Mutating routes (`POST`/`DELETE`) use the strict
`origin_guard` from `quotes/security.py`.

None of these routes ever reads the credential store (sanity-tested):
history rows hold only quote requests/responses, never credentials.
"""

import csv
import io
import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response

from . import db
from .quotes.models import HistoryEntry, HistoryPage, HistorySummary, SavedLane, SavedLaneIn
from .quotes.security import DEFAULT_ALLOWED_ORIGINS, get_org_id, origin_guard

router = APIRouter(prefix="/api", tags=["quote-history"])

CSV_COLUMNS = [
    "quoted_at",
    "tool",
    "kind",
    "from_zip",
    "to_zip",
    "provider",
    "carrier",
    "service_name",
    "amount_usd",
    "currency",
    "transit_days",
    "rate_kind",
    "basis",
    "environment",
    "package_ref",
    "quote_id",
]

# A cell starting with any of these (spreadsheet formula prefixes, or a
# tab/CR that could smuggle one past a naive viewer) is defanged by a
# leading single quote (formula-injection guard, spec §6).
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _guard_cell(value: object) -> str:
    text = "" if value is None else str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return "'" + text
    return text


def _origin_guard_lenient(request: Request) -> None:
    """The same relaxed Origin check as `routes_carriers._origin_guard_lenient`
    (R5), duplicated here because this file can't import from that one
    without creating a cross-task coupling, and `quotes/security.py` is
    owned by task 0/4, not this task.
    """
    origin = request.headers.get("origin")
    if origin is None:
        return
    allowed = getattr(request.app.state, "allowed_origins", frozenset(DEFAULT_ALLOWED_ORIGINS))
    if origin == "null" or origin not in allowed:
        raise HTTPException(status_code=403, detail={"error": "forbidden_origin"})


def _db_path(request: Request):
    return request.app.state.db_path


# --- saved lanes -------------------------------------------------------------


def _row_to_lane(row) -> SavedLane:
    lane = json.loads(row["lane_json"])
    return SavedLane(
        id=row["id"],
        created_at=row["created_at"],
        name=row["name"],
        from_zip=lane["from_zip"],
        to_zip=lane["to_zip"],
        residential=lane.get("residential", False),
        accessorials=lane.get("accessorials", []),
    )


@router.get("/lanes", dependencies=[Depends(_origin_guard_lenient)])
def list_lanes(request: Request, org_id: str = Depends(get_org_id)) -> list[SavedLane]:
    with db.connect(_db_path(request)) as conn:
        rows = db.list_lanes(conn, org_id)
    return [_row_to_lane(row) for row in rows]


@router.post("/lanes", status_code=201, dependencies=[Depends(origin_guard)])
def create_lane(lane_in: SavedLaneIn, request: Request, org_id: str = Depends(get_org_id)) -> SavedLane:
    row = {
        "id": uuid.uuid4().hex,
        "org_id": org_id,
        "name": lane_in.name,
        "lane_json": json.dumps(
            {
                "from_zip": lane_in.from_zip,
                "to_zip": lane_in.to_zip,
                "residential": lane_in.residential,
                "accessorials": lane_in.accessorials,
            }
        ),
        "created_at": datetime.now(UTC).isoformat(),
    }
    with db.connect(_db_path(request)) as conn:
        try:
            db.insert_lane(conn, row)
        except db.DuplicateLaneName:
            raise HTTPException(status_code=409, detail={"error": "duplicate_lane_name"}) from None
    return _row_to_lane(row)


@router.delete("/lanes/{lane_id}", status_code=204, dependencies=[Depends(origin_guard)])
def delete_lane(lane_id: str, request: Request, org_id: str = Depends(get_org_id)) -> None:
    with db.connect(_db_path(request)) as conn:
        deleted = db.delete_lane(conn, org_id, lane_id)
    if not deleted:
        raise HTTPException(status_code=404, detail={"error": "not_found"})
    return None


# --- quote history -----------------------------------------------------------


def _lines_with_package_ref(kind: str, response: dict):
    """Yields `(line_dict, effective_package_ref)` across one stored
    response, parcel or freight (spec §6's summary/CSV rule: "cheapest_cents
    = min amount over all lines (parcel: packages[].lines; freight:
    ltl+ftl+parcel.lines)").

    A parcel-mode `RateLine.package_ref` isn't set by the engine for the
    plain parcel quote endpoint (only for freight's scaled parcel lines),
    so for `kind == "parcel"` the package's own `ref` is the fallback.
    """
    if kind == "parcel":
        for pkg in response.get("packages") or []:
            pkg_ref = pkg.get("ref")
            for line in pkg.get("lines") or []:
                yield line, line.get("package_ref") or pkg_ref
    else:
        for line in response.get("ltl") or []:
            yield line, line.get("package_ref")
        for line in response.get("ftl") or []:
            yield line, line.get("package_ref")
        parcel = response.get("parcel")
        if parcel:
            for line in parcel.get("lines") or []:
                yield line, line.get("package_ref")


def _summary(row) -> HistorySummary:
    response = json.loads(row["response_json"])
    request_body = json.loads(row["request_json"])
    lane = request_body.get("lane") or {}
    lines = [line for line, _ in _lines_with_package_ref(row["kind"], response)]
    cheapest_cents = min((line["amount_cents"] for line in lines), default=None)
    providers = sorted({line["provider"] for line in lines})
    return HistorySummary(
        id=row["id"],
        created_at=row["created_at"],
        tool=row["tool"],
        kind=row["kind"],
        from_zip=lane.get("from_zip", ""),
        to_zip=lane.get("to_zip", ""),
        cheapest_cents=cheapest_cents,
        providers=providers,
    )


@router.get("/quotes/history.csv", dependencies=[Depends(_origin_guard_lenient)])
def export_history_csv(request: Request, org_id: str = Depends(get_org_id)) -> Response:
    """Registered before `GET /api/quotes/history/{entry_id}` (not that it
    would collide — `history.csv` is one path segment, `history/{id}` is
    two — but the task brief asks for this order defensively).
    """
    with db.connect(_db_path(request)) as conn:
        rows = db.list_quote_history(conn, org_id, limit=db.QUOTE_HISTORY_KEEP, offset=0)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    for row in rows:  # already newest-first (db.list_quote_history's ORDER BY)
        response = json.loads(row["response_json"])
        lane = response.get("lane") or {}
        quoted_at = response.get("quoted_at", "")
        for line, package_ref in _lines_with_package_ref(row["kind"], response):
            amount_usd = str((Decimal(line["amount_cents"]) / 100).quantize(Decimal("0.01")))
            cells = [
                quoted_at,
                row["tool"],
                row["kind"],
                lane.get("from_zip", ""),
                lane.get("to_zip", ""),
                line.get("provider"),
                line.get("carrier"),
                line.get("service_name"),
                amount_usd,
                line.get("currency"),
                line.get("transit_days"),
                line.get("rate_kind"),
                line.get("basis"),
                line.get("environment"),
                package_ref,
                line.get("quote_id"),
            ]
            writer.writerow([_guard_cell(cell) for cell in cells])

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=quote-history.csv"},
    )


@router.get("/quotes/history/{entry_id}", dependencies=[Depends(_origin_guard_lenient)])
def get_history_entry(entry_id: str, request: Request, org_id: str = Depends(get_org_id)) -> HistoryEntry:
    with db.connect(_db_path(request)) as conn:
        row = db.get_quote_history(conn, org_id, entry_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"error": "not_found"})
    return HistoryEntry(
        id=row["id"],
        created_at=row["created_at"],
        tool=row["tool"],
        kind=row["kind"],
        request=json.loads(row["request_json"]),
        response=json.loads(row["response_json"]),
    )


@router.get("/quotes/history", dependencies=[Depends(_origin_guard_lenient)])
def list_history(
    request: Request,
    org_id: str = Depends(get_org_id),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> HistoryPage:
    with db.connect(_db_path(request)) as conn:
        rows = db.list_quote_history(conn, org_id, limit, offset)
        total = db.count_quote_history(conn, org_id)
    return HistoryPage(items=[_summary(row) for row in rows], total=total)


@router.delete("/quotes/history", dependencies=[Depends(origin_guard)])
def clear_history(request: Request, org_id: str = Depends(get_org_id)) -> dict:
    with db.connect(_db_path(request)) as conn:
        deleted = db.clear_quote_history(conn, org_id)
    return {"deleted": deleted}
