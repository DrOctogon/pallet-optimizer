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
