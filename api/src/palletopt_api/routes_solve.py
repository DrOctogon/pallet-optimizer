"""`POST /api/solve` (design spec §4.3, §6).

A plain `def` route: FastAPI runs synchronous handlers in a threadpool, and
the solver (NumPy/OR-Tools) is itself synchronous CPU-bound work.
"""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from palletopt_solver import Inputs, solve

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
