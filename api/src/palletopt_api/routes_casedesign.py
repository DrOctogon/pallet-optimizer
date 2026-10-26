"""`/api/case-design`, `/api/boards` and `/api/case-presets` (design spec
§5.2 worker pool, §6.1 endpoints; task P9).
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from palletopt_solver import Inputs, solve
from palletopt_solver.casedesign import design_cases
from palletopt_solver.casedesign.catalog import BOARDS, CASE_PRESETS
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.innerdesign import (
    INNER_STYLE_DESCRIPTIONS,
    PAPERBOARDS,
    CaseDesignInputsV3,
    design_cases_v3,
)
from pydantic import Field

from .models import CaseDesignReportRequest
from .report_case import build_case_report
from .report_vehicle import (
    UnitLoadOutOfVehicleBoundsError,
    build_unit_load,
    solve_vehicle_for_report,
)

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


class _CaseDesignRoute(APIRoute):
    """Preserve Phase 2 error locs on this POST route only."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def preserve_v2_errors(request: Request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                errors = [
                    {**error, "loc": ("body", *error["loc"][2:])}
                    if tuple(error["loc"][:2]) == ("body", 2)
                    else error
                    for error in exc.errors()
                ]
                raise RequestValidationError(errors, body=exc.body) from None

        return preserve_v2_errors


def case_design_endpoint(
    inputs: Annotated[CaseDesignInputs | CaseDesignInputsV3, Field(discriminator="schema_version")],
    request: Request,
) -> dict:
    executor = request.app.state.case_executor
    try:
        if isinstance(inputs, CaseDesignInputsV3):
            result = design_cases_v3(inputs, executor=executor)
        else:
            result = design_cases(inputs, executor=executor)
    except Exception:
        logger.exception("case design failed")
        return JSONResponse(status_code=500, content={"error": "case_design_failed"})
    if result.meta.pool_degraded and executor is not None:
        _replace_degraded_pool(request.app)
    return result.model_dump(mode="json")


router.add_api_route(
    "/case-design", case_design_endpoint, methods=["POST"], route_class_override=_CaseDesignRoute
)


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
    """`POST /api/case-design/report.pdf` (§9, §10, task P11, A4):
    re-solves server-side (never trusts client-supplied candidate
    geometry), dispatching v2/v3 inputs the same way `/api/case-design`
    does, picks the candidate by `candidate_key`, re-solves its
    `pallet_case` via `solve()` (the same logic `/api/solve` uses), then
    renders the PDF (case spec, pallet page, and an optional vehicle page
    when `req.vehicle_load` is set) for `pallet_solution_key` (or the
    best solution when null).
    """
    executor = request.app.state.case_executor
    try:
        if isinstance(req.inputs, CaseDesignInputsV3):
            result = design_cases_v3(req.inputs, executor=executor)
        else:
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

    vehicle_result = None
    vehicle_unit_load = None
    if req.vehicle_load is not None:
        try:
            vehicle_unit_load = build_unit_load(
                "case", req.inputs.pallet, solution, candidate.units_per_pallet
            )
            vehicle_result = solve_vehicle_for_report(req.vehicle_load, vehicle_unit_load, executor=executor)
        except UnitLoadOutOfVehicleBoundsError as exc:
            return JSONResponse(
                status_code=422,
                content={
                    "detail": [{"loc": ["body", "vehicle_load"], "msg": str(exc), "type": "value_error"}]
                },
            )
        except Exception:
            logger.exception("vehicle load solve failed")
            return JSONResponse(status_code=500, content={"error": "report_failed"})

    try:
        pdf_bytes = build_case_report(
            req, candidate, pallet_result, solution, vehicle_result, vehicle_unit_load
        )
    except Exception:
        logger.exception("case design report build failed")
        return JSONResponse(status_code=500, content={"error": "report_failed"})

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="case-design-report.pdf"'},
    )
