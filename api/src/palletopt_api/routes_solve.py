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

    try:
        pdf_bytes = build_report(req, result, solution, snapshot_png)
    except Exception:
        logger.exception("report build failed")
        return JSONResponse(status_code=500, content={"error": "solve_failed"})

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="pallet-report.pdf"'},
    )
