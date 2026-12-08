"""The org seam and the Origin guard (spec §3.2, §3.3; A-I1, A-I2).

`get_org_id` is the ONE place an org id is produced. Every carriers,
quotes, lanes and history route takes `org_id: str = Depends(get_org_id)`.
Phase 5 (SaaS) replaces its body; no route changes.

`origin_guard` is default-deny: a missing Origin, the literal "null", or
any origin not exactly in `app.state.allowed_origins` is a 403. Mutating
requests must also send `Content-Type: application/json`.
"""

from fastapi import HTTPException, Request

LOCAL_ORG_ID = "local"
DEFAULT_ALLOWED_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def get_org_id(request: Request) -> str:
    return LOCAL_ORG_ID


def parse_allowed_origins(raw: str | None) -> frozenset[str]:
    if not raw:
        return frozenset(DEFAULT_ALLOWED_ORIGINS)
    return frozenset(o.strip().rstrip("/") for o in raw.split(",") if o.strip())


def origin_guard(request: Request) -> None:
    origins = request.headers.getlist("origin")
    if len(origins) > 1:
        raise HTTPException(status_code=403, detail={"error": "forbidden_origin"})
    origin = origins[0] if origins else None
    allowed: frozenset[str] = getattr(
        request.app.state, "allowed_origins", frozenset(DEFAULT_ALLOWED_ORIGINS)
    )
    if origin is None or origin == "null" or origin not in allowed:
        raise HTTPException(status_code=403, detail={"error": "forbidden_origin"})
    if request.method in {"POST", "PUT", "PATCH"}:
        content_type = request.headers.get("content-type", "")
        if content_type.split(";")[0].strip().lower() != "application/json":
            raise HTTPException(status_code=415, detail={"error": "json_required"})


def origin_guard_lenient(request: Request) -> None:
    """A relaxed Origin check for the lenient GET routes only (R5/R26):
    `GET /api/carriers`, `GET /api/lanes`, and every `GET
    /api/quotes/history...` route (including the CSV export).

    Spec §3.3's guard is default-deny for "the carriers routes", but a
    same-origin `fetch` doesn't always send `Origin` on a simple GET (no
    custom headers, no preflight) -- browsers vary. Rejecting a GET with
    no Origin header at all would break the normal web client. So GET
    accepts a *missing* Origin, but still rejects a *present* foreign,
    `null`, or duplicated (R18/M1) Origin. `PUT`/`DELETE`/`POST` always
    use the strict `origin_guard` above.

    R26 (A2-I1): this is the ONE copy -- `routes_carriers.py` and
    `routes_history.py` both import it rather than keeping their own
    (the second copy, in `routes_history.py`, had drifted out of sync
    with the `headers.getlist()` duplicate-Origin fix applied here).
    """
    origins = request.headers.getlist("origin")
    if len(origins) > 1:
        raise HTTPException(status_code=403, detail={"error": "forbidden_origin"})
    origin = origins[0] if origins else None
    if origin is None:
        return
    allowed: frozenset[str] = getattr(
        request.app.state, "allowed_origins", frozenset(DEFAULT_ALLOWED_ORIGINS)
    )
    if origin == "null" or origin not in allowed:
        raise HTTPException(status_code=403, detail={"error": "forbidden_origin"})
