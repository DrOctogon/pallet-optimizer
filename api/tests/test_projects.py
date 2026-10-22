import json
import sqlite3
import time
import uuid

from palletopt_api.main import create_app


def _make_payload(valid_inputs, name="Untitled project"):
    return {
        "name": name,
        "unit_system": "metric",
        "inputs": valid_inputs,
        "selected_solution_key": None,
    }


def test_project_create_get(client, valid_inputs):
    payload = _make_payload(valid_inputs)
    create_resp = client.post("/api/projects", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["version"] == 1
    assert created["name"] == payload["name"]

    get_resp = client.get(f"/api/projects/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json() == created


def test_project_list_newest_first(client, valid_inputs):
    first = client.post("/api/projects", json=_make_payload(valid_inputs, "First")).json()
    time.sleep(0.01)
    second = client.post("/api/projects", json=_make_payload(valid_inputs, "Second")).json()

    listing = client.get("/api/projects").json()
    ids = [p["id"] for p in listing]
    assert ids.index(second["id"]) < ids.index(first["id"])


def test_project_list_tiebreak_same_updated_at(client, db_path, valid_inputs):
    now = "2024-01-01T00:00:00+00:00"
    conn = sqlite3.connect(db_path)
    try:
        for project_id in ("aaa", "bbb"):
            conn.execute(
                "INSERT INTO projects "
                "(id, name, unit_system, inputs_json, selected_solution_key, "
                "version, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (project_id, project_id, "metric", json.dumps(valid_inputs), None, 1, now, now),
            )
        conn.commit()
    finally:
        conn.close()

    listing = client.get("/api/projects").json()
    ids = [p["id"] for p in listing]
    assert ids == ["bbb", "aaa"]


def test_project_put_increments_version(client, valid_inputs):
    created = client.post("/api/projects", json=_make_payload(valid_inputs)).json()
    update_payload = {**_make_payload(valid_inputs, "Renamed"), "version": 1}

    put_resp = client.put(f"/api/projects/{created['id']}", json=update_payload)
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["version"] == 2
    assert updated["name"] == "Renamed"
    assert updated["id"] == created["id"]
    assert updated["created_at"] == created["created_at"]


def test_project_put_conflict(client, valid_inputs):
    created = client.post("/api/projects", json=_make_payload(valid_inputs)).json()
    update_payload = {**_make_payload(valid_inputs), "version": 1}

    first_put = client.put(f"/api/projects/{created['id']}", json=update_payload)
    assert first_put.status_code == 200
    assert first_put.json()["version"] == 2

    second_put = client.put(f"/api/projects/{created['id']}", json=update_payload)
    assert second_put.status_code == 409
    assert second_put.json() == {"error": "version_conflict", "current_version": 2}


def test_project_unknown_404(client, valid_inputs):
    unknown_id = uuid.uuid4().hex
    update_payload = {**_make_payload(valid_inputs), "version": 1}

    assert client.get(f"/api/projects/{unknown_id}").status_code == 404
    assert client.put(f"/api/projects/{unknown_id}", json=update_payload).status_code == 404
    assert client.delete(f"/api/projects/{unknown_id}").status_code == 404


def test_project_rejects_schema_version_2(client, valid_inputs):
    bad_inputs = {**valid_inputs, "schema_version": 2}
    resp = client.post("/api/projects", json=_make_payload(bad_inputs))
    assert resp.status_code == 422


def test_stored_unsupported_schema_500(client, db_path):
    bad_inputs_json = json.dumps(
        {
            "schema_version": 2,
            "mode": "single_sku_case",
            "case": {},
            "pallet": {},
            "constraints": {},
        }
    )
    project_id = uuid.uuid4().hex
    now = "2024-01-01T00:00:00+00:00"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO projects "
            "(id, name, unit_system, inputs_json, selected_solution_key, version, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (project_id, "Legacy", "metric", bad_inputs_json, None, 1, now, now),
        )
        conn.commit()
    finally:
        conn.close()

    resp = client.get(f"/api/projects/{project_id}")
    assert resp.status_code == 500
    assert resp.json() == {"error": "unsupported_project_schema"}


def test_internal_error_hides_traceback(client, monkeypatch):
    import palletopt_api.db as db

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(db, "list_projects", boom)

    resp = client.get("/api/projects")
    assert resp.status_code == 500
    assert resp.json() == {"error": "internal_error"}
    assert "Traceback" not in resp.text
    assert "boom" not in resp.text


def test_persists_across_apps(valid_inputs, tmp_path):
    shared_db_path = tmp_path / "shared.db"
    from fastapi.testclient import TestClient

    client_a = TestClient(create_app(shared_db_path))
    created = client_a.post("/api/projects", json=_make_payload(valid_inputs)).json()

    client_b = TestClient(create_app(shared_db_path))
    resp = client_b.get(f"/api/projects/{created['id']}")
    assert resp.status_code == 200
    assert resp.json() == created
