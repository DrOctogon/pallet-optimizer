"""`/api/case-design`, `/api/boards` and `/api/case-presets` (design spec
§5.2 worker pool, §6.1 endpoints; task P9).
"""

import logging

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from palletopt_solver import Inputs, solve
from palletopt_solver.casedesign import design_cases
from palletopt_solver.casedesign.catalog import BOARDS, CASE_PRESETS
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.innerdesign import INNER_STYLE_DESCRIPTIONS, PAPERBOARDS

from .models import CaseDesignReportRequest
from .report_case import build_case_report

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


@router.get("/paperboards")
def paperboards_endpoint() -> dict:
    """Spec §4.2 paperboard table plus one label/description per inner
    style (task I1's `INNER_STYLE_DESCRIPTIONS`, task A2): each entry is
    `"<label>: <description>."`, split on the first `": "`.
    """
    styles = []
    for key, text in INNER_STYLE_DESCRIPTIONS.items():
        label, _, description = text.partition(": ")
        styles.append({"key": key, "label": label, "description": description})
    return {
        "paperboards": [board.model_dump(mode="json") for board in PAPERBOARDS],
        "styles": styles,
    }


@router.post("/case-design/report.pdf")
def case_design_report_endpoint(req: CaseDesignReportRequest, request: Request) -> Response:
    """`POST /api/case-design/report.pdf` (§9, task P11): re-solves
    server-side (never trusts client-supplied candidate geometry), picks
    the candidate by `candidate_key`, re-solves its `pallet_case` via
    `solve()` (the same logic `/api/solve` uses), then renders the
    two-page PDF for `pallet_solution_key` (or the best solution when
    null).
    """
    executor = request.app.state.case_executor
    try:
        result = design_cases(req.inputs, executor=executor)
    except Exception:
        logger.exception("case design failed")
        return JSONResponse(status_code=500, content={"error": "case_design_failed"})
    if result.meta.pool_degraded and executor is not None:
        _replace_degraded_pool(request.app)

    candidate = next((c for c in result.candidates if c.candidate_key == req.candidate_key), None)
    if candidate is None:
        return JSONResponse(status_code=404, content={"error": "candidate_not_found"})

    pallet_inputs = Inputs(
        schema_version=1,
        mode="single_sku_case",
        case=candidate.pallet_case,
        pallet=req.inputs.pallet,
        constraints=req.inputs.constraints,
    )
    try:
        pallet_result = solve(pallet_inputs)
    except Exception:
        logger.exception("case design pallet solve failed")
        return JSONResponse(status_code=500, content={"error": "solve_failed"})

    if req.pallet_solution_key is not None:
        solution = next(
            (s for s in pallet_result.solutions if s.solution_key == req.pallet_solution_key), None
        )
        if solution is None:
            return JSONResponse(status_code=404, content={"error": "pallet_solution_not_found"})
    elif pallet_result.solutions:
        solution = pallet_result.solutions[0]
    else:
        logger.error("candidate %s has no pallet solutions on re-solve", req.candidate_key)
        return JSONResponse(status_code=500, content={"error": "solve_failed"})

    try:
        pdf_bytes = build_case_report(req, candidate, pallet_result, solution)
    except Exception:
        logger.exception("case design report build failed")
        return JSONResponse(status_code=500, content={"error": "report_failed"})

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="case-design-report.pdf"'},
    )
