"""`POST /api/solve` (design spec §4.3, §6).

A plain `def` route: FastAPI runs synchronous handlers in a threadpool, and
the solver (NumPy/OR-Tools) is itself synchronous CPU-bound work.
"""

import logging

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from palletopt_solver import Inputs, solve

from .models import ReportRequest
from .report import InvalidSnapshotError, build_report, decode_snapshot
from .report_vehicle import (
    UnitLoadOutOfVehicleBoundsError,
    build_unit_load,
    solve_vehicle_for_report,
)

logger = logging.getLogger("palletopt_api")

router = APIRouter(prefix="/api", tags=["solve"])


@router.post("/solve")
def solve_endpoint(inputs: Inputs) -> dict:
    try:
        result = solve(inputs)
    except Exception:
        logger.exception("solve failed")
        return JSONResponse(status_code=500, content={"error": "solve_failed"})
    return result.model_dump(mode="json")


@router.post("/report.pdf")
def report_endpoint(req: ReportRequest) -> Response:
    """`POST /api/report.pdf` (§9): re-solves server-side (never trusts
    client-supplied geometry) and renders a PDF for `req.solution_key`.
    The snapshot is validated before the (expensive) re-solve so a bad
    upload is rejected cheaply.
    """
    try:
        snapshot_png = decode_snapshot(req.snapshot_png_base64)
    except InvalidSnapshotError:
        return JSONResponse(status_code=422, content={"error": "invalid_snapshot"})

    try:
        result = solve(req.inputs)
    except Exception:
        logger.exception("solve failed")
        return JSONResponse(status_code=500, content={"error": "solve_failed"})

    solution = next((s for s in result.solutions if s.solution_key == req.solution_key), None)
    if solution is None:
        return JSONResponse(status_code=404, content={"error": "unknown_solution_key"})

    vehicle_result = None
    vehicle_unit_load = None
    if req.vehicle_load is not None:
        try:
            vehicle_unit_load = build_unit_load(
                "pallet", req.inputs.pallet, solution, solution.cases_per_pallet
            )
            vehicle_result = solve_vehicle_for_report(req.vehicle_load, vehicle_unit_load)
        except UnitLoadOutOfVehicleBoundsError as exc:
            return JSONResponse(
                status_code=422,
                content={
                    "detail": [{"loc": ["body", "vehicle_load"], "msg": str(exc), "type": "value_error"}]
                },
            )
        except Exception:
            logger.exception("vehicle load solve failed")
            return JSONResponse(status_code=500, content={"error": "solve_failed"})

    try:
        pdf_bytes = build_report(req, result, solution, snapshot_png, vehicle_result, vehicle_unit_load)
    except Exception:
        logger.exception("report build failed")
        return JSONResponse(status_code=500, content={"error": "solve_failed"})

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="pallet-report.pdf"'},
    )
