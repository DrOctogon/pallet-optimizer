"""Tests for `/api/cases`: the saved case library CRUD (design spec §7;
global-constraints.md "CustomCase shape").
"""

import uuid


def _valid_case_payload(name: str = "My RSC case") -> dict:
    return {
        "name": name,
        "basis": "inside",
        "dims_mm": {"length": 300.0, "width": 200.0, "height": 150.0},
        "style": "rsc",
        "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
        "allowances": None,
        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
        "rounding_mm": 1.0,
    }


def test_case_create_and_list(client):
    payload = _valid_case_payload()
    create_resp = client.post("/api/cases", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["version"] == 1
    assert created["name"] == payload["name"]
    assert created["dims_mm"] == payload["dims_mm"]
    assert created["board"] == payload["board"]
    assert "id" in created and "created_at" in created and "updated_at" in created

    listing = client.get("/api/cases")
    assert listing.status_code == 200
    assert listing.json() == [created]


def test_case_list_name_ascending_then_id(client):
    client.post("/api/cases", json=_valid_case_payload("Charlie"))
    client.post("/api/cases", json=_valid_case_payload("Alpha"))
    client.post("/api/cases", json=_valid_case_payload("Bravo"))

    listing = client.get("/api/cases").json()
    assert [c["name"] for c in listing] == ["Alpha", "Bravo", "Charlie"]


def test_case_with_allowances_round_trips(client):
    payload = _valid_case_payload()
    payload["allowances"] = {"length_t": 1.0, "width_t": 1.0, "height_t": 1.0}
    resp = client.post("/api/cases", json=payload)
    assert resp.status_code == 201
    assert resp.json()["allowances"] == payload["allowances"]


def test_case_put_increments_version(client):
    created = client.post("/api/cases", json=_valid_case_payload()).json()
    update_payload = {**_valid_case_payload("Renamed"), "version": 1}

    put_resp = client.put(f"/api/cases/{created['id']}", json=update_payload)
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["version"] == 2
    assert updated["name"] == "Renamed"
    assert updated["id"] == created["id"]
    assert updated["created_at"] == created["created_at"]


def test_case_put_conflict(client):
    created = client.post("/api/cases", json=_valid_case_payload()).json()
    update_payload = {**_valid_case_payload(), "version": 1}

    first_put = client.put(f"/api/cases/{created['id']}", json=update_payload)
    assert first_put.status_code == 200
    assert first_put.json()["version"] == 2

    second_put = client.put(f"/api/cases/{created['id']}", json=update_payload)
    assert second_put.status_code == 409
    assert second_put.json() == {"error": "version_conflict", "current_version": 2}


def test_case_put_unknown_404(client):
    unknown_id = uuid.uuid4().hex
    update_payload = {**_valid_case_payload(), "version": 1}
    resp = client.put(f"/api/cases/{unknown_id}", json=update_payload)
    assert resp.status_code == 404
    assert resp.json() == {"error": "not_found"}


def test_case_delete(client):
    created = client.post("/api/cases", json=_valid_case_payload()).json()

    delete_resp = client.delete(f"/api/cases/{created['id']}")
    assert delete_resp.status_code == 204
    assert client.get("/api/cases").json() == []

    delete_again = client.delete(f"/api/cases/{created['id']}")
    assert delete_again.status_code == 404
    assert delete_again.json() == {"error": "not_found"}


def test_case_name_too_long_422(client):
    payload = _valid_case_payload("x" * 81)
    resp = client.post("/api/cases", json=payload)
    assert resp.status_code == 422


def test_case_name_empty_422(client):
    payload = _valid_case_payload("")
    resp = client.post("/api/cases", json=payload)
    assert resp.status_code == 422
