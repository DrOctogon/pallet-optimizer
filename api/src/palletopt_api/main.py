"""FastAPI application factory for `palletopt_api` (design spec §6, §7)."""

import logging
import multiprocessing
import os
import traceback
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from palletopt_solver import SOLVER_VERSION
from palletopt_solver.casedesign.sweep import solve_job
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db
from .quotes.credentials import FileCredentialStore
from .quotes.security import parse_allowed_origins
from .routes_carriers import router as carriers_router
from .routes_casedesign import router as casedesign_router
from .routes_cases import router as cases_router
from .routes_history import router as history_router
from .routes_mixed import router as mixed_router
from .routes_pallets import router as pallets_router
from .routes_projects import router as projects_router
from .routes_quotes import router as quotes_router
from .routes_shipping import router as shipping_router
from .routes_solve import router as solve_router
from .routes_vehicles import router as vehicles_router

logger = logging.getLogger("palletopt_api")


def _default_db_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "palletopt.db"


def _contract_solve_request_path() -> Path:
    """The v1 solve contract request (`docs/contract/`), used to warm the
    case-design worker pool (spec §5.2) with one trivial solve.
    """
    return Path(__file__).resolve().parents[3] / "docs" / "contract" / "solve-request.v1.example.json"


def _build_case_executor() -> ProcessPoolExecutor:
    """Spec §5.2: `max_workers = min(4, os.cpu_count())`, `spawn` context."""
    workers = min(4, os.cpu_count() or 1)
    return ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))


def _warm_case_executor(executor: ProcessPoolExecutor) -> None:
    payload = _contract_solve_request_path().read_text(encoding="utf-8")
    executor.submit(solve_job, payload, False).result()


def _default_credentials_path() -> Path:
    """Phase 6 C6: carrier credentials live beside the DB, never inside it."""
    return Path(__file__).resolve().parents[2] / "data" / "credentials.json"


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

    # Spec §5.2: read the off switch once here, not inside the lifespan
    # handler (which only runs when the app is driven as a context
    # manager, e.g. real uvicorn serving or `with TestClient(app) as c`).
    casedesign_workers_env = os.environ.get("PALLETOPT_CASEDESIGN_WORKERS")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if casedesign_workers_env != "0":
            executor = _build_case_executor()
            _warm_case_executor(executor)
            app.state.case_executor = executor
        else:
            app.state.case_executor = None
        yield
        executor = app.state.case_executor
        if executor is not None:
            executor.shutdown(wait=True)

    app = FastAPI(title="palletopt-api", lifespan=lifespan)
    app.state.db_path = resolved_db_path
    # Phase 6 (spec §3, C6, C10): read once at construction, like PALLETOPT_DB.
    credentials_env = os.environ.get("PALLETOPT_CREDENTIALS")
    app.state.credentials_path = Path(credentials_env) if credentials_env else _default_credentials_path()
    # R14 (A-C1): build the ONE `FileCredentialStore` for this app here,
    # synchronously, instead of lazily memoizing it on the first request.
    # A lazy "if state.credential_store is None: build it" check-then-act
    # is a race: two concurrent first requests (plausible right after
    # startup, or any time two PUTs land close together -- FastAPI runs
    # sync path functions in a thread pool) can each see `None` and each
    # build their own store/lock pair, so one's write silently clobbers
    # the other's. Building it once, here, makes that impossible.
    app.state.credential_store = FileCredentialStore(app.state.credentials_path)
    app.state.quotes_fake = os.environ.get("PALLETOPT_QUOTES_FAKE") == "1"
    app.state.allowed_origins = parse_allowed_origins(os.environ.get("PALLETOPT_ALLOWED_ORIGINS"))
    # Default until/unless the lifespan runs (e.g. a bare `TestClient(app)`
    # never entered as a context manager): no pool, `design_cases` runs
    # serial, per §5.2 ("With `None` it runs serial").
    app.state.case_executor = None

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "solver_version": SOLVER_VERSION}

    app.include_router(pallets_router)
    app.include_router(projects_router)
    app.include_router(solve_router)
    app.include_router(cases_router)
    app.include_router(casedesign_router)
    app.include_router(vehicles_router)
    app.include_router(mixed_router)
    app.include_router(shipping_router)
    app.include_router(carriers_router)
    app.include_router(quotes_router)
    app.include_router(history_router)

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
