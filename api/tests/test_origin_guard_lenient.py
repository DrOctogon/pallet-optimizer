"""R26 (A2-I1): one shared `origin_guard_lenient` lives in
`quotes/security.py`; `routes_carriers.py` and `routes_history.py` both
import it (no local copies). Re-runs the review's I1 repro -- a
hand-built ASGI `Request` carrying two `Origin` headers, since
`TestClient`/httpx can't send a genuine duplicate header -- against
every lenient GET route's ACTUAL wired-in dependency callable (not just
the function the module happens to import), so a route silently wired
to a different/local copy would still be caught.
"""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Request
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from palletopt_api.main import create_app
from palletopt_api.quotes.security import DEFAULT_ALLOWED_ORIGINS
from palletopt_api.quotes.security import origin_guard_lenient as SHARED_GUARD

ORIGIN = "http://localhost:5173"

_LENIENT_GET_PATHS = (
    "/api/carriers",
    "/api/lanes",
    "/api/quotes/history",
    "/api/quotes/history.csv",
    "/api/quotes/history/{entry_id}",
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    app = create_app(tmp_path / "t.db")
    return TestClient(app, raise_server_exceptions=False)


def _route_dependency_callables(app, path: str, method: str = "GET") -> list:
    """The actual callables wired into a route's `dependencies=[...]`
    (not what the module happens to import at the top) -- the only way
    to be sure a route hasn't been quietly re-pointed at a local copy.
    This FastAPI version wraps each `include_router`'d router behind an
    opaque `_IncludedRouter` wrapper on `app.routes`; its real `APIRoute`
    objects live on `wrapper.original_router.routes`."""
    candidates = list(app.routes)
    for route in app.routes:
        sub_router = getattr(route, "original_router", None)
        if sub_router is not None:
            candidates.extend(sub_router.routes)
    for route in candidates:
        if isinstance(route, APIRoute) and route.path == path and method in route.methods:
            return [dep.dependency for dep in route.dependencies]
    raise AssertionError(f"no route found for {method} {path}")


# --- no copies: every lenient route's ACTUAL dependency is the shared func -


@pytest.mark.parametrize("path", _LENIENT_GET_PATHS)
def test_every_lenient_route_is_wired_to_the_shared_function(path, tmp_path, monkeypatch):
    """R26: no route may be wired to a local/duplicate copy -- the
    dependency callable FastAPI will actually invoke must be the exact
    `quotes.security.origin_guard_lenient` object."""
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    app = create_app(tmp_path / "t.db")
    callables = _route_dependency_callables(app, path)
    assert SHARED_GUARD in callables, f"{path} is not wired to the shared origin_guard_lenient"


# --- hand-built ASGI Request: duplicate Origin header, every lenient route --


def _request_with_raw_headers(
    headers: list[tuple[bytes, bytes]], *, path: str = "/x", method: str = "GET"
) -> Request:
    """Same technique as `test_phase6_seams.py`'s `origin_guard` repro:
    `TestClient`/httpx can't be made to send two `Origin` headers (a real
    browser never does either), so the ASGI scope is built by hand."""
    app_stub = SimpleNamespace(state=SimpleNamespace(allowed_origins=frozenset(DEFAULT_ALLOWED_ORIGINS)))
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": b"",
        "headers": headers,
        "app": app_stub,
    }
    return Request(scope)


@pytest.mark.parametrize("path", _LENIENT_GET_PATHS)
def test_lenient_guard_rejects_duplicate_origin_headers_for_every_route(path, tmp_path, monkeypatch):
    """I1 repro: `routes_history.py`'s four lenient GET routes used to
    carry their own pre-R18a copy of this guard (Starlette's
    `headers.get()`, first-Origin-wins) instead of the fixed
    `headers.getlist()` version -- re-run against the REAL callable each
    route is wired to (via `_route_dependency_callables`, not a direct
    import), so a regressed/duplicated copy on just one route is caught
    even if the module-level import still looks correct."""
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    app = create_app(tmp_path / "t.db")
    [guard] = _route_dependency_callables(app, path)
    request = _request_with_raw_headers(
        [(b"origin", b"http://localhost:5173"), (b"origin", b"http://evil.example")],
        path=path,
    )
    with pytest.raises(HTTPException) as exc:
        guard(request)
    assert exc.value.status_code == 403


def test_lenient_guard_allows_a_single_origin_header():
    request = _request_with_raw_headers([(b"origin", b"http://localhost:5173")])
    SHARED_GUARD(request)  # does not raise


# --- parametrized TestClient: every lenient GET still allows no-Origin -----
# --- and an allowed Origin, while still rejecting null/foreign --------------


@pytest.mark.parametrize(
    "path", ["/api/carriers", "/api/lanes", "/api/quotes/history", "/api/quotes/history.csv"]
)
def test_lenient_get_routes_allow_missing_origin_and_allowed_origin(client, path):
    assert client.get(path, headers={}).status_code == 200
    assert client.get(path, headers={"Origin": ORIGIN}).status_code == 200


@pytest.mark.parametrize(
    "path", ["/api/carriers", "/api/lanes", "/api/quotes/history", "/api/quotes/history.csv"]
)
def test_lenient_get_routes_reject_null_and_foreign_origin(client, path):
    assert client.get(path, headers={"Origin": "null"}).status_code == 403
    assert client.get(path, headers={"Origin": "https://evil.example"}).status_code == 403


def test_history_entry_route_lenient_origin_but_404_for_missing_id(client):
    """`/api/quotes/history/{id}` can't return 200 for a nonexistent id,
    but the Origin guard (a FastAPI route dependency) still runs BEFORE
    the 404 -- missing/allowed Origin reach the 404, null/foreign never
    do."""
    missing = "/api/quotes/history/does-not-exist"
    assert client.get(missing, headers={}).status_code == 404
    assert client.get(missing, headers={"Origin": ORIGIN}).status_code == 404
    assert client.get(missing, headers={"Origin": "null"}).status_code == 403
    assert client.get(missing, headers={"Origin": "https://evil.example"}).status_code == 403
