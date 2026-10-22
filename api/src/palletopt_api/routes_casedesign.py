"""`/api/case-design`, `/api/boards` and `/api/case-presets` (design spec
§5.2 worker pool, §6.1 endpoints; task P9).
"""

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from palletopt_solver.casedesign import design_cases
from palletopt_solver.casedesign.catalog import BOARDS, CASE_PRESETS
from palletopt_solver.casedesign.models import CaseDesignInputs

logger = logging.getLogger("palletopt_api")

router = APIRouter(prefix="/api", tags=["case-design"])


def _replace_degraded_pool(app) -> None:
    """§5.2 "crashed worker": once a request's result comes back with
    `meta.pool_degraded`, swap in a fresh pool for later requests (this
    request itself already fell back to serial inside `design_cases`).
    Imports `main` lazily to avoid a `main` <-> `routes_casedesign` import
    cycle (`main` includes this module's router).
    """
    from . import main as _main

    old_executor = app.state.case_executor
    app.state.case_executor = _main._build_case_executor()
    if old_executor is not None:
        old_executor.shutdown(wait=False, cancel_futures=True)


@router.post("/case-design")
def case_design_endpoint(inputs: CaseDesignInputs, request: Request) -> dict:
    executor = request.app.state.case_executor
    try:
        result = design_cases(inputs, executor=executor)
    except Exception:
        logger.exception("case design failed")
        return JSONResponse(status_code=500, content={"error": "case_design_failed"})
    if result.meta.pool_degraded and executor is not None:
        _replace_degraded_pool(request.app)
    return result.model_dump(mode="json")


@router.get("/boards")
def boards_endpoint() -> dict:
    return {"boards": [board.model_dump(mode="json") for board in BOARDS]}


@router.get("/case-presets")
def case_presets_endpoint() -> dict:
    return {"presets": [preset.model_dump(mode="json") for preset in CASE_PRESETS]}
