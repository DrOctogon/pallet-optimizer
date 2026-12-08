"""`POST /api/shipping/estimate` (Phase 6 spec §2.5, task 7).

No credentials and no Origin guard (it's pure maths over the request
body, never a carrier call) -- but a JSON `Content-Type` is still
required, mirroring `quotes/security.py`'s `origin_guard` content-type
check without needing the Origin check itself.

`get_today` is the one seam for "today": the solver's dated `RuleSet`
(`current_rules(today)`) depends on it, and tests override this
dependency to freeze the clock instead of monkeypatching `date.today`.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from palletopt_solver.shipping.freight import estimate
from palletopt_solver.shipping.models import EstimateRequest, EstimateResult

router = APIRouter(prefix="/api", tags=["shipping"])


def get_today() -> date:
    return date.today()


def _require_json_content_type(request: Request) -> None:
    content_type = request.headers.get("content-type", "")
    if content_type.split(";")[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail={"error": "json_required"})


@router.post("/shipping/estimate", dependencies=[Depends(_require_json_content_type)])
def shipping_estimate(req: EstimateRequest, today: Annotated[date, Depends(get_today)]) -> EstimateResult:
    return estimate(req, today)
