"""`POST /api/mixed-pallet` (design spec §6, §7, A-I1; task A1).

`run_mixed(app, inputs)` is the one shared helper for both mixed-pallet
routes (seams §2.1): the solve route below uses it, and task A2's PDF
route (`POST /api/mixed-pallet/report.pdf`) reuses it unchanged. It
re-solves through the shared lifespan pool (`app.state.case_executor`,
same pool every feature uses, never its own) and swaps in a fresh pool
whenever the result comes back `meta.pool_degraded` -- the exact
check-and-replace `routes_casedesign.py` already does for case design.

422 shape (seams §2.1b, R16): ordinary pydantic field errors (the §4.1
cross-field rules, §4.4 pre-search limits) pass straight through
FastAPI's own request validation, already at `["body", "skus", ...]`
because `MixedPalletInputs`'s own model validators raise with that loc.
Only `MixedLimitError` -- raised during the build itself when every
candidate plan was abandoned at `MAX_PALLETS` -- needs a hand-built 422
here, at `["body", "skus"]` with `msg = err.message` (R16).
"""

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from palletopt_solver.mixed import MixedPalletInputs, MixedPalletResult, build_mixed_pallets
from palletopt_solver.mixed.limits import MixedLimitError

from .routes_casedesign import _replace_degraded_pool

logger = logging.getLogger("palletopt_api")

router = APIRouter(prefix="/api", tags=["mixed-pallet"])


def run_mixed(app, inputs: MixedPalletInputs) -> MixedPalletResult:
    """Re-solve `inputs` through `app.state.case_executor`, swapping in a
    fresh pool when the result comes back `pool_degraded` (seams §2.1,
    same seam as `routes_casedesign.py`). Lets `MixedLimitError` (R16)
    propagate; callers map it to a 422.
    """
    executor = app.state.case_executor
    result = build_mixed_pallets(inputs, executor=executor)
    if result.meta.pool_degraded and executor is not None:
        _replace_degraded_pool(app)
    return result


@router.post("/mixed-pallet")
def mixed_pallet_endpoint(inputs: MixedPalletInputs, request: Request) -> dict:
    try:
        result = run_mixed(request.app, inputs)
    except MixedLimitError as exc:
        return JSONResponse(
            status_code=422,
            content={"detail": [{"loc": ["body", "skus"], "msg": exc.message, "type": "value_error"}]},
        )
    except Exception:
        logger.exception("mixed-pallet build failed")
        return JSONResponse(status_code=500, content={"error": "mixed_pallet_failed"})
    return result.model_dump(mode="json")
