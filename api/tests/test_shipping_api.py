"""`POST /api/shipping/estimate` (Phase 6 spec §2.5, task 7).

No credentials, no Origin guard (pure maths) -- but JSON content type is
still required. The clock is injected via `routes_shipping.get_today`, a
FastAPI dependency the tests override to freeze "today".
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from palletopt_api import routes_shipping
from palletopt_api.main import create_app
from palletopt_solver.shipping.rules import current_rules

JSON_HEADERS = {"Content-Type": "application/json"}


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "t.db")
    return TestClient(app, raise_server_exceptions=False)


def _e1_package() -> dict:
    return {
        "schema_version": 1,
        "packages": [{"ref": "c1", "length_mm": 400, "width_mm": 300, "height_mm": 250, "weight_kg": 12}],
    }


def _f1_handling_unit() -> dict:
    return {
        "schema_version": 1,
        "handling_units": [
            {
                "ref": "B1",
                "length_mm": 1219.2,
                "width_mm": 1016,
                "height_mm": 550,
                "weight_kg": 99.0,
                "count": 1,
            }
        ],
    }


# --- happy path -------------------------------------------------------------


def test_estimate_packages_only_returns_200(client):
    r = client.post("/api/shipping/estimate", json=_e1_package(), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["schema_version"] == 1
    assert len(body["packages"]) == 1
    pkg = body["packages"][0]
    assert pkg["ref"] == "c1"
    by_carrier = pkg["by_carrier"]
    assert set(by_carrier) == {"fedex", "ups", "usps"}
    assert by_carrier["fedex"]["billable_lb"] >= by_carrier["fedex"]["actual_lb_up"]
    assert body["shipment"] is None


def test_estimate_handling_units_only_returns_200(client):
    r = client.post("/api/shipping/estimate", json=_f1_handling_unit(), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert len(body["handling_units"]) == 1
    hu = body["handling_units"][0]
    assert hu["ref"] == "B1"
    assert hu["nmfc_class"]
    assert body["shipment"] is not None
    assert body["shipment"]["pallets"] == 1
    assert body["packages"] == []


def test_estimate_no_origin_header_needed(client):
    """Pure maths: no Origin at all still succeeds (no origin_guard)."""
    r = client.post("/api/shipping/estimate", json=_e1_package(), headers=JSON_HEADERS)
    assert r.status_code == 200


# --- JSON content-type required ---------------------------------------------


def test_estimate_requires_json_content_type(client):
    r = client.post("/api/shipping/estimate", content=b"not json", headers={"Content-Type": "text/plain"})
    assert r.status_code == 415
    assert r.json()["error"] == "json_required"


def test_estimate_missing_content_type_rejected(client):
    r = client.post("/api/shipping/estimate", content=b"{}")
    assert r.status_code == 415


# --- §2.5 validation limits (422 with loc) -----------------------------------


def test_estimate_rejects_too_many_packages(client):
    req = {
        "schema_version": 1,
        "packages": [
            {"ref": f"c{i}", "length_mm": 100, "width_mm": 100, "height_mm": 100, "weight_kg": 1}
            for i in range(201)
        ],
    }
    r = client.post("/api/shipping/estimate", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "packages"]


def test_estimate_rejects_too_many_handling_units(client):
    req = {
        "schema_version": 1,
        "handling_units": [
            {
                "ref": f"B{i}",
                "length_mm": 1000,
                "width_mm": 1000,
                "height_mm": 500,
                "weight_kg": 50,
                "count": 1,
            }
            for i in range(61)
        ],
    }
    r = client.post("/api/shipping/estimate", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "handling_units"]


def test_estimate_rejects_count_over_max(client):
    req = _f1_handling_unit()
    req["handling_units"][0]["count"] = 2001
    r = client.post("/api/shipping/estimate", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "handling_units", 0, "count"]


def test_estimate_rejects_weight_over_max(client):
    req = _e1_package()
    req["packages"][0]["weight_kg"] = 50001
    r = client.post("/api/shipping/estimate", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "packages", 0, "weight_kg"]


def test_estimate_rejects_dimension_over_max(client):
    req = _e1_package()
    req["packages"][0]["length_mm"] = 20001
    r = client.post("/api/shipping/estimate", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "packages", 0, "length_mm"]


def test_estimate_rejects_both_lists_empty(client):
    req = {"schema_version": 1, "packages": [], "handling_units": []}
    r = client.post("/api/shipping/estimate", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422


# --- `today` dependency override --------------------------------------------


def test_estimate_today_dependency_is_overridable(client):
    frozen = date(2026, 1, 1)
    client.app.dependency_overrides[routes_shipping.get_today] = lambda: frozen
    try:
        r = client.post("/api/shipping/estimate", json=_e1_package(), headers=JSON_HEADERS)
    finally:
        client.app.dependency_overrides.pop(routes_shipping.get_today, None)
    assert r.status_code == 200
    expected = current_rules(frozen).effective_from.isoformat()
    assert r.json()["rules_effective_from"] == expected
