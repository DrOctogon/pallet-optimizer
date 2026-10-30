"""Shared pytest fixtures for the palletopt_api test suite."""

import copy

import httpx
import pytest
from fastapi.testclient import TestClient
from palletopt_api.main import create_app


def _wire_format_inputs() -> dict:
    """A Wire Format `Inputs` example (global-constraints.md): the §1
    criterion-1 starter case on the GMA 48x40 preset pallet.
    """
    return {
        "schema_version": 1,
        "mode": "single_sku_case",
        "case": {
            "id": None,
            "length_mm": 406.4,
            "width_mm": 304.8,
            "height_mm": 254.0,
            "weight_kg": 9.97903214,
            "allowed_upright": ["H"],
        },
        "pallet": {
            "name": "GMA 48x40 in",
            "length_mm": 1219.2,
            "width_mm": 1016.0,
            "height_mm": 152.4,
            "weight_kg": 21.8,
        },
        "constraints": {
            "max_load_height_mm": 1524.0,
            "max_gross_weight_kg": 997.9032,
            "max_overhang_mm": {"length": 0.0, "width": 0.0},
            "max_underhang_mm": {"length": None, "width": None},
            "max_layers": None,
        },
    }


@pytest.fixture(autouse=True)
def _casedesign_workers_env(monkeypatch, request):
    """Task P9 / spec §5.2 off switch: every test runs with the
    case-design worker pool off, except `test_pool_enabled_smoke`, which
    sets `PALLETOPT_CASEDESIGN_WORKERS` itself.
    """
    if request.node.name != "test_pool_enabled_smoke":
        monkeypatch.setenv("PALLETOPT_CASEDESIGN_WORKERS", "0")


@pytest.fixture(autouse=True)
def _no_real_network(monkeypatch):
    """R20: no test may ever reach the real network. `quote_http.make_client`
    falls back to the real `httpx.HTTPTransport` whenever a caller doesn't
    inject its own `transport` (tests should always inject an
    `httpx.MockTransport`, but a mistake here must fail loudly and
    instantly rather than make an outbound call -- Task 7 hit EasyPost
    live by accident this way). `TestClient`/`httpx.MockTransport` never
    go through `HTTPTransport.handle_request`, so they're unaffected.
    """

    def _blocked(self, request):
        raise RuntimeError("network disabled in tests")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _blocked)


@pytest.fixture
def db_path(tmp_path):
    """The on-disk sqlite path backing the `client` fixture's app, exposed
    separately so tests can open a second connection to the same file.
    """
    return tmp_path / "t.db"


@pytest.fixture
def client(db_path):
    return TestClient(create_app(db_path), raise_server_exceptions=False)


@pytest.fixture
def valid_inputs() -> dict:
    """A fresh deep copy of the Wire Format `Inputs` example dict."""
    return copy.deepcopy(_wire_format_inputs())
