"""Tests for project `vehicle_load` persistence, v3 projects and the
`inputs` union's extension to `CaseDesignInputsV3` (task A3; design spec
§6-§8; global-constraints.md Wire Formats, Review Focus 4).
"""

import json
import sqlite3
import uuid

import palletopt_api.db as db
import pytest
from palletopt_solver.vehicle import VEHICLE_PRESETS

GMA = (1219.2, 1016.0)


def _preset_vehicle_dict(key: str) -> dict:
    return next(v for v in VEHICLE_PRESETS if v.key == key).model_dump(mode="json")


def _vehicle_settings(vehicle_key: str = "us-53-van") -> dict:
    return {
        "vehicle": _preset_vehicle_dict(vehicle_key),
        "gap_mm": 0.0,
        "allow_rotation": True,
        "rank_by_vehicle": False,
    }


def _v2_case_design_inputs() -> dict:
    """A minimal, field-valid `CaseDesignInputs` v2 request, matching
    `test_projects_v2.py::_valid_case_design_inputs`."""
    return {
        "schema_version": 2,
        "mode": "case_design",
        "product": {
            "name": "widget",
            "length_mm": 100.0,
            "width_mm": 50.0,
            "height_mm": 200.0,
            "weight_kg": 0.5,
            "allowed_upright": ["H"],
        },
        "clearance": {"length_mm": 0.0, "width_mm": 0.0, "height_mm": 0.0},
        "case": {
            "style": "rsc",
            "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
            "allowances": None,
            "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
            "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
            "rounding_mm": 1.0,
            "allowed_upright": ["H"],
        },
        "sizing": {"kind": "search", "counts": [12]},
        "limits": {
            "max_inside_mm": {"length": None, "width": None, "height": None},
            "max_case_gross_kg": None,
            "warn_case_gross_kg": 23.0,
            "max_aspect_ratio": None,
        },
        "library_cases": [],
        "pallet": {
            "name": "GMA 48\u00d740 in",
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


def _v3_case_design_inputs(inner=None) -> dict:
    """The v2 request + `schema_version: 3` + `inner`, per
    global-constraints.md's v3 request wire format."""
    return {**_v2_case_design_inputs(), "schema_version": 3, "inner": inner}


def _payload(inputs: dict, *, vehicle_load: dict | None = None, name: str = "Project") -> dict:
    return {
        "name": name,
        "unit_system": "metric",
        "inputs": inputs,
        "selected_solution_key": None,
        "vehicle_load": vehicle_load,
    }


# --- create / get / update-to-null / delete: no orphan row -----------------


def test_project_vehicle_load_create_get(client):
    payload = _payload(_v3_case_design_inputs(), vehicle_load=_vehicle_settings())
    create_resp = client.post("/api/projects", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["vehicle_load"]["vehicle"]["key"] == "us-53-van"
    assert created["vehicle_load"]["rank_by_vehicle"] is False

    get_resp = client.get(f"/api/projects/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json() == created


def test_project_vehicle_load_update_to_null_deletes_row(client, db_path):
    payload = _payload(_v3_case_design_inputs(), vehicle_load=_vehicle_settings())
    created = client.post("/api/projects", json=payload).json()

    update_payload = {**_payload(_v3_case_design_inputs(), vehicle_load=None), "version": 1}
    put_resp = client.put(f"/api/projects/{created['id']}", json=update_payload)
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["vehicle_load"] is None

    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute("SELECT 1 FROM project_vehicle WHERE project_id = ?", (created["id"],)).fetchone()
    finally:
        conn.close()
    assert row is None


def test_project_delete_removes_vehicle_row_no_orphan(client, db_path):
    payload = _payload(_v3_case_design_inputs(), vehicle_load=_vehicle_settings())
    created = client.post("/api/projects", json=payload).json()

    delete_resp = client.delete(f"/api/projects/{created['id']}")
    assert delete_resp.status_code == 204

    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute("SELECT 1 FROM project_vehicle WHERE project_id = ?", (created["id"],)).fetchone()
    finally:
        conn.close()
    assert row is None


# --- failure injected after the project write: neither row persists -------


def test_vehicle_insert_failure_leaves_neither_row(client, db_path, monkeypatch):
    def _boom(conn, project_id, vehicle_load_json):
        raise RuntimeError("boom")

    monkeypatch.setattr(db, "upsert_project_vehicle", _boom)

    payload = _payload(_v3_case_design_inputs(), vehicle_load=_vehicle_settings())
    resp = client.post("/api/projects", json=payload)
    assert resp.status_code == 500

    conn = sqlite3.connect(db_path)
    try:
        projects = conn.execute("SELECT 1 FROM projects").fetchall()
        vehicles = conn.execute("SELECT 1 FROM project_vehicle").fetchall()
    finally:
        conn.close()
    assert projects == []
    assert vehicles == []


@pytest.mark.parametrize("clear", [False, True])
def test_vehicle_update_failure_rolls_back_both_rows(client, db_path, monkeypatch, clear):
    payload = _payload(_v3_case_design_inputs(), vehicle_load=_vehicle_settings())
    created = client.post("/api/projects", json=payload).json()
    original_upsert = db.upsert_project_vehicle

    def fail_after_vehicle_write(conn, project_id, vehicle_load_json):
        original_upsert(conn, project_id, vehicle_load_json)
        raise RuntimeError("after vehicle write")

    monkeypatch.setattr(db, "upsert_project_vehicle", fail_after_vehicle_write)
    settings = None if clear else {**_vehicle_settings(), "gap_mm": 10.0, "rank_by_vehicle": True}
    changed = {**payload, "name": "Changed", "vehicle_load": settings, "version": 1}
    assert client.put(f"/api/projects/{created['id']}", json=changed).status_code == 500
    assert client.get(f"/api/projects/{created['id']}").json() == created


def test_vehicle_settings_replace_all_fields(client):
    payload = _payload(_v3_case_design_inputs(), vehicle_load=_vehicle_settings())
    created = client.post("/api/projects", json=payload).json()
    settings = {**_vehicle_settings(), "gap_mm": 12.5, "allow_rotation": False, "rank_by_vehicle": True}
    settings["vehicle"]["name"] = "Edited van"
    url = f"/api/projects/{created['id']}"
    response = client.put(url, json={**payload, "vehicle_load": settings, "version": 1})
    assert response.status_code == 200
    assert response.json()["version"] == 2
    assert response.json()["vehicle_load"] == settings
    assert client.get(url).json() == response.json()


def test_stale_update_preserves_vehicle(client):
    payload = _payload(_v3_case_design_inputs(), vehicle_load=_vehicle_settings())
    created = client.post("/api/projects", json=payload).json()
    url = f"/api/projects/{created['id']}"
    assert client.put(url, json={**payload, "version": 1}).status_code == 200
    assert client.put(url, json={**payload, "vehicle_load": None, "version": 1}).status_code == 409
    assert client.get(url).json()["vehicle_load"] == created["vehicle_load"]


def test_vehicle_delete_failure_rolls_back_project_delete(client, db_path):
    payload = _payload(_v3_case_design_inputs(), vehicle_load=_vehicle_settings())
    created = client.post("/api/projects", json=payload).json()
    with sqlite3.connect(db_path) as conn:
        conn.executescript("""
            CREATE TRIGGER fail_project_delete BEFORE DELETE ON projects
            BEGIN SELECT RAISE(ABORT, 'injected delete failure'); END;
        """)
    url = f"/api/projects/{created['id']}"
    assert client.delete(url).status_code == 500
    assert client.get(url).json() == created


def test_project_vehicle_schema_matches_spec(client, db_path):
    with sqlite3.connect(db_path) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(project_vehicle)")}
    assert columns == {"project_id", "vehicle_json", "gap_mm", "allow_rotation", "rank_by_vehicle"}


# --- Review Focus 4: a Phase 2 project opens and re-saves as v3 -----------


def test_phase2_project_resaves_v3(tmp_path):
    """Open a real copy of a Phase 2 DB (built here from Phase 2 `init_db`
    plus a v2 project row), get it, then PUT it back as v3 with
    `inner: null` -- 200 and the version increments."""
    from fastapi.testclient import TestClient
    from palletopt_api.main import create_app

    phase2_db = tmp_path / "phase2-copy.db"
    source_db = tmp_path / "phase2-source.db"
    # Schema snapshot from Phase 2 init_db at 42fa4e1; deliberately does
    # not use today's initializer to build the pre-migration database.
    conn = sqlite3.connect(source_db)
    try:
        conn.executescript(
            """
            CREATE TABLE schema_version (version INTEGER NOT NULL);
            INSERT INTO schema_version (version) VALUES (1);
            CREATE TABLE projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                unit_system TEXT NOT NULL,
                inputs_json TEXT NOT NULL,
                selected_solution_key TEXT,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            );
            CREATE TABLE custom_pallets (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, length_mm REAL NOT NULL,
                width_mm REAL NOT NULL, height_mm REAL NOT NULL, weight_kg REAL NOT NULL,
                created_at TEXT
            );
            CREATE TABLE custom_cases (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, inside_l REAL NOT NULL,
                inside_w REAL NOT NULL, inside_h REAL NOT NULL, spec_json TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1, created_at TEXT, updated_at TEXT
            );
            """
        )
        project_id = uuid.uuid4().hex
        now = "2024-01-01T00:00:00+00:00"
        conn.execute(
            "INSERT INTO projects "
            "(id, name, unit_system, inputs_json, selected_solution_key, version, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                project_id,
                "Phase 2 project",
                "metric",
                json.dumps(_v2_case_design_inputs()),
                None,
                1,
                now,
                now,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    source = sqlite3.connect(source_db)
    copy = sqlite3.connect(phase2_db)
    try:
        source.backup(copy)
    finally:
        source.close()
        copy.close()

    client = TestClient(create_app(phase2_db))

    get_resp = client.get(f"/api/projects/{project_id}")
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["inputs"]["schema_version"] == 2
    assert body["vehicle_load"] is None

    v3_payload = {
        **_payload(_v3_case_design_inputs(inner=None), name="Phase 2 project"),
        "version": 1,
    }
    put_resp = client.put(f"/api/projects/{project_id}", json=v3_payload)
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["version"] == 2
    assert updated["inputs"]["schema_version"] == 3
    assert updated["inputs"]["inner"] is None
    assert client.get(f"/api/projects/{project_id}").json() == updated
    with sqlite3.connect(phase2_db) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"custom_vehicles", "project_vehicle"} <= tables
    with sqlite3.connect(source_db) as conn:
        original = json.loads(conn.execute("SELECT inputs_json FROM projects").fetchone()[0])
    assert original["schema_version"] == 2


def test_old_db_gains_both_new_tables_on_startup(tmp_path):
    """An old (pre-A3) DB gains `custom_vehicles` and `project_vehicle` on
    startup, without a migration framework (design spec §7, §10)."""
    old_db = tmp_path / "old.db"
    conn = sqlite3.connect(old_db)
    try:
        conn.executescript(
            """
            CREATE TABLE schema_version (version INTEGER NOT NULL);
            INSERT INTO schema_version (version) VALUES (1);
            CREATE TABLE projects (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, unit_system TEXT NOT NULL,
                inputs_json TEXT NOT NULL, selected_solution_key TEXT,
                version INTEGER NOT NULL DEFAULT 1, created_at TEXT, updated_at TEXT
            );
            """
        )
        conn.commit()
    finally:
        conn.close()

    db.init_db(old_db)

    conn = sqlite3.connect(old_db)
    try:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
    finally:
        conn.close()
    assert "custom_vehicles" in tables
    assert "project_vehicle" in tables


# --- Duplicate: POST with the shared payload's vehicle_load -> stored -----


def test_duplicate_shared_payload_vehicle_load_stored(client):
    """A \"Duplicate\" POST re-sends the shared payload's `vehicle_load`
    alongside `inputs` (design spec §8); the copy keeps its own stored
    row, independent of the original."""
    original_payload = _payload(
        _v3_case_design_inputs(), vehicle_load=_vehicle_settings("us-53-van"), name="Original"
    )
    original = client.post("/api/projects", json=original_payload).json()

    duplicate_payload = _payload(
        _v3_case_design_inputs(), vehicle_load=_vehicle_settings("us-53-van"), name="Original (copy)"
    )
    duplicate_resp = client.post("/api/projects", json=duplicate_payload)
    assert duplicate_resp.status_code == 201
    duplicate = duplicate_resp.json()
    assert duplicate["id"] != original["id"]
    assert duplicate["vehicle_load"] == original["vehicle_load"]

    get_resp = client.get(f"/api/projects/{duplicate['id']}")
    assert get_resp.json()["vehicle_load"]["vehicle"]["key"] == "us-53-van"


# --- v1 and v2 projects without vehicle_load stay unchanged ----------------


def test_v1_project_without_vehicle_load_unchanged(client, valid_inputs):
    payload = _payload(valid_inputs, name="V1 project")
    created = client.post("/api/projects", json=payload).json()
    assert created["vehicle_load"] is None
    assert created["inputs"]["schema_version"] == 1

    get_resp = client.get(f"/api/projects/{created['id']}")
    assert get_resp.json()["vehicle_load"] is None


def test_v2_project_without_vehicle_load_unchanged(client):
    payload = _payload(_v2_case_design_inputs(), name="V2 project")
    created = client.post("/api/projects", json=payload).json()
    assert created["vehicle_load"] is None
    assert created["inputs"]["schema_version"] == 2


def test_v3_project_with_inner_round_trips(client):
    inner = {
        "style": "rte",
        "board": {
            "key": "sbs-18",
            "name": "SBS 18 pt",
            "caliper_mm": 0.457,
            "grammage_gsm": 396.0,
            "derived": False,
        },
        "blank": {"glue_mm": 15.0, "tuck_mm": 15.0},
        "clearance_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
        "allowed_upright": ["H", "W", "L"],
        "sizing": {"kind": "designed", "units_per_inner": [6]},
    }
    payload = _payload(_v3_case_design_inputs(inner=inner), vehicle_load=_vehicle_settings())
    created = client.post("/api/projects", json=payload).json()
    assert created["inputs"]["schema_version"] == 3
    assert created["inputs"]["inner"]["style"] == "rte"

    get_resp = client.get(f"/api/projects/{created['id']}")
    assert get_resp.json() == created
