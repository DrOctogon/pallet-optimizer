"""Tests for v2 (case design) projects and the projects inputs union
(design spec §7; global-constraints.md "CustomCase shape").
"""

import json
import shutil
import sqlite3
import uuid
from pathlib import Path

import palletopt_api.db as db
from fastapi.testclient import TestClient
from palletopt_api.main import create_app


def _valid_case_design_inputs() -> dict:
    """A minimal, field-valid `CaseDesignInputs` request, matching
    `solver/tests/casedesign/test_limits.py::valid_request`."""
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


def _make_v2_payload(inputs: dict, name: str = "Case design project") -> dict:
    return {
        "name": name,
        "unit_system": "metric",
        "inputs": inputs,
        "selected_solution_key": None,
    }


def test_v2_project_create_get(client):
    payload = _make_v2_payload(_valid_case_design_inputs())
    create_resp = client.post("/api/projects", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["version"] == 1
    assert created["inputs"]["mode"] == "case_design"
    assert created["inputs"]["schema_version"] == 2

    get_resp = client.get(f"/api/projects/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json() == created


def test_v2_project_put_round_trip(client):
    inputs = _valid_case_design_inputs()
    created = client.post("/api/projects", json=_make_v2_payload(inputs)).json()
    update_payload = {**_make_v2_payload(inputs, "Renamed"), "version": 1}

    put_resp = client.put(f"/api/projects/{created['id']}", json=update_payload)
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["version"] == 2
    assert updated["name"] == "Renamed"
    assert updated["inputs"]["mode"] == "case_design"


def test_v2_project_appears_in_list(client):
    created = client.post("/api/projects", json=_make_v2_payload(_valid_case_design_inputs())).json()
    listing = client.get("/api/projects").json()
    assert created["id"] in [p["id"] for p in listing]


def test_v1_project_still_works_unchanged(client, valid_inputs):
    payload = {
        "name": "V1 project",
        "unit_system": "metric",
        "inputs": valid_inputs,
        "selected_solution_key": None,
    }
    create_resp = client.post("/api/projects", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["inputs"]["mode"] == "single_sku_case"
    assert created["inputs"]["schema_version"] == 1

    get_resp = client.get(f"/api/projects/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json() == created


def test_stored_bogus_mode_500(client, db_path):
    bad_inputs_json = json.dumps({"schema_version": 2, "mode": "bogus", "foo": "bar"})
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


def test_existing_slice1_db_opens(tmp_path, valid_inputs):
    """Opening a copy of a real slice 1 database must keep old `projects`
    rows loadable and must create `custom_cases` without a migration
    framework (design spec §7, §10)."""
    real_db = Path(__file__).resolve().parents[1] / "data" / "palletopt.db"
    tmp_db = tmp_path / "slice1.db"
    if real_db.exists():
        shutil.copy(real_db, tmp_db)
    else:
        db.init_db(tmp_db)

    project_id = uuid.uuid4().hex
    now = "2024-01-01T00:00:00+00:00"
    conn = sqlite3.connect(tmp_db)
    try:
        conn.execute(
            "INSERT INTO projects "
            "(id, name, unit_system, inputs_json, selected_solution_key, version, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (project_id, "Legacy v1", "metric", json.dumps(valid_inputs), None, 1, now, now),
        )
        conn.commit()
    finally:
        conn.close()

    client = TestClient(create_app(tmp_db))
    get_resp = client.get(f"/api/projects/{project_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["inputs"]["mode"] == "single_sku_case"

    cases_resp = client.get("/api/cases")
    assert cases_resp.status_code == 200
    assert cases_resp.json() == []
