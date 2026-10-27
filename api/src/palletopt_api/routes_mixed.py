"""`POST /api/mixed-pallet` and `POST /api/mixed-pallet/report.pdf`
(design spec §6, §7, §9, A-I1; tasks A1, A2).

`run_mixed(app, inputs)` is the one shared helper for both mixed-pallet
routes (seams §2.1): the solve route below uses it, and the PDF route
(task A2) reuses it unchanged. It re-solves through the shared lifespan
pool (`app.state.case_executor`, same pool every feature uses, never its
own) and swaps in a fresh pool whenever the result comes back
`meta.pool_degraded` -- the exact check-and-replace `routes_casedesign.py`
already does for case design.

422 shape (seams §2.1b, R16): ordinary pydantic field errors (the §4.1
cross-field rules, §4.4 pre-search limits) pass straight through
FastAPI's own request validation, already at `["body", "skus", ...]`
because `MixedPalletInputs`'s own model validators raise with that loc.
`MixedLimitError` -- raised during the build itself when every candidate
plan was abandoned at `MAX_PALLETS` -- needs a hand-built 422 on both
routes, at `["body", "skus"]` with `msg = err.message` (R16). The PDF
route additionally maps an unrecognised `build_ids` entry to a 422 at
`["body", "build_ids", i]` (spec §6 report row).
"""

import logging

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from palletopt_solver.mixed import MixedPalletInputs, MixedPalletResult, build_mixed_pallets
from palletopt_solver.mixed.limits import MixedLimitError

from .report_mixed import MixedReportRequest, TooManyBuildIdsError, UnknownBuildIdError, build_mixed_report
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


@router.post("/mixed-pallet/report.pdf")
def mixed_pallet_report_endpoint(req: MixedReportRequest, request: Request) -> Response:
    """`POST /api/mixed-pallet/report.pdf` (design spec §6, §9; task A2):
    re-solves server-side through the same `run_mixed` helper (never
    trusts client geometry), then renders the PDF (`report_mixed.py`).
    """
    try:
        result = run_mixed(request.app, req.inputs)
    except MixedLimitError as exc:
        return JSONResponse(
            status_code=422,
            content={"detail": [{"loc": ["body", "skus"], "msg": exc.message, "type": "value_error"}]},
        )
    except Exception:
        logger.exception("mixed-pallet report solve failed")
        return JSONResponse(status_code=500, content={"error": "mixed_pallet_report_failed"})

    try:
        pdf_bytes = build_mixed_report(req, result)
    except TooManyBuildIdsError:
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {
                        "loc": ["body", "build_ids"],
                        "msg": "Choose at most 60 builds for one PDF.",
                        "type": "value_error",
                    }
                ]
            },
        )
    except UnknownBuildIdError as exc:
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {
                        "loc": ["body", "build_ids", exc.index],
                        "msg": f"unknown build_id {exc.build_id!r}",
                        "type": "value_error",
                    }
                ]
            },
        )
    except Exception:
        logger.exception("mixed-pallet report build failed")
        return JSONResponse(status_code=500, content={"error": "mixed_pallet_report_failed"})

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="mixed-pallet-report.pdf"'},
    )
