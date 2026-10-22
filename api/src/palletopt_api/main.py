"""FastAPI application factory for `palletopt_api` (design spec §6, §7)."""

import logging
import os
import traceback
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from palletopt_solver import SOLVER_VERSION
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db
from .routes_cases import router as cases_router
from .routes_pallets import router as pallets_router
from .routes_projects import router as projects_router
from .routes_solve import router as solve_router

logger = logging.getLogger("palletopt_api")


def _default_db_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "palletopt.db"


def _resolve_db_path(db_path: str | os.PathLike | None) -> Path:
    if db_path is not None:
        return Path(db_path)
    env_path = os.environ.get("PALLETOPT_DB")
    if env_path:
        return Path(env_path)
    return _default_db_path()


def create_app(db_path: str | os.PathLike | None = None) -> FastAPI:
    """Build the FastAPI app, resolving and initializing its SQLite store
    immediately (schema creation happens at construction, not lazily).
    """
    resolved_db_path = _resolve_db_path(db_path)
    resolved_db_path.parent.mkdir(parents=True, exist_ok=True)
    db.init_db(resolved_db_path)

    app = FastAPI(title="palletopt-api")
    app.state.db_path = resolved_db_path

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "solver_version": SOLVER_VERSION}

    app.include_router(pallets_router)
    app.include_router(projects_router)
    app.include_router(solve_router)
    app.include_router(cases_router)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Our own routes raise HTTPException with a structured dict `detail`
        # (e.g. {"error": "not_found"}); return that verbatim. Anything else
        # (e.g. FastAPI's own unknown-route 404) keeps the default shape.
        content = exc.detail if isinstance(exc.detail, dict) else {"detail": exc.detail}
        return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)

    @app.exception_handler(Exception)
    async def internal_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "Unhandled exception in %s %s\n%s", request.method, request.url.path, traceback.format_exc()
        )
        return JSONResponse(status_code=500, content={"error": "internal_error"})

    return app


app = create_app()
