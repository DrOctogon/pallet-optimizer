"""Tests for `POST /api/case-design`, `GET /api/boards`,
`GET /api/case-presets`, and the lifespan-owned worker pool (design spec
§5.2, §6.1; task P9).

P8's committed `docs/contract/case-design-*.v2.example.json` files don't
exist yet, so the contract round-trip test below builds the plan's Wire
Format v2 request directly (the same request as
`solver/tests/casedesign/test_sweep.py::_base`, spec §1 criteria 1/2's
worked example) and asserts shape plus the worked-example candidate
numbers in place of an exact-file comparison. P8 adds that file.
"""

import copy
import os

import palletopt_api.routes_casedesign as routes_casedesign
from fastapi.testclient import TestClient
from palletopt_api.main import create_app
from palletopt_solver.casedesign import limits as climits


def _case_design_request() -> dict:
    """Wire Format v2 request matching spec §1 criterion 1/2's worked
    example: product 100x50x200mm H-only, RSC on board C, GMA 48x40 in
    pallet, search count 12 (same request as
    `solver/tests/casedesign/test_sweep.py::_base`)."""
    return {
        "schema_version": 2,
        "mode": "case_design",
        "product": {
            "name": "",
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


def _without_timings(body: dict) -> dict:
    body = copy.deepcopy(body)
    body["meta"].pop("timings_ms", None)
    return body


# --- POST /api/case-design: contract round trip (P8 adds the exact file) --


def test_case_design_criterion2_worked_example(client):
    """Shape plus the §1 criterion 1/2 worked-example candidate numbers,
    in place of P8's not-yet-merged exact-file comparison."""
    resp = client.post("/api/case-design", json=_case_design_request())
    assert resp.status_code == 200
    body = resp.json()

    assert body["schema_version"] == 2
    assert "solver_version" in body
    assert isinstance(body["candidates"], list) and body["candidates"]
    assert isinstance(body["excluded"], list)
    assert body["meta"]["pool_degraded"] is False

    target_key = "rsc|c|4000|2,2,4|0|408000x158000x216000|12|H"
    candidate = next(c for c in body["candidates"] if c["candidate_key"] == target_key)
    assert candidate["units_per_pallet"] == 1224
    assert candidate["pallet"]["cases_per_layer"] == 17
    assert candidate["pallet"]["layers"] == 6
    assert candidate["pallet"]["family"] == "pinwheel"
    assert candidate["pallet"]["proven_optimal"] is True


def test_case_design_422_loc_for_count_below_minimum(client):
    body = _case_design_request()
    body["sizing"]["counts"] = [0]
    resp = client.post("/api/case-design", json=body)
    assert resp.status_code == 422
    locs = [tuple(entry["loc"]) for entry in resp.json()["detail"]]
    assert any("sizing" in loc for loc in locs)


def test_case_design_422_loc_for_candidate_cap(client):
    """A search request whose `counts` would produce over
    `MAX_RAW_CANDIDATES` raw candidates (spec §4.4) is a fast 422 on
    `sizing`, not an expensive solve."""
    body = _case_design_request()
    # 480 = 2^5*3*5 has the most ordered 3-factorizations (189) of any
    # value <= climits.MAX_COUNT (500); 60 copies (== MAX_COUNTS) * 189 *
    # 2 orientations (H only) = 22,680 > MAX_RAW_CANDIDATES (20,000).
    assert climits.MAX_COUNT >= 480
    assert climits.MAX_COUNTS >= 60
    body["sizing"]["counts"] = [480] * 60
    resp = client.post("/api/case-design", json=body)
    assert resp.status_code == 422
    locs = [tuple(entry["loc"]) for entry in resp.json()["detail"]]
    assert ("body", "sizing") in locs


def test_case_design_500_on_unexpected_error(client, monkeypatch, caplog):
    def _boom(inputs, *, executor=None):
        raise RuntimeError("case design exploded")

    monkeypatch.setattr(routes_casedesign, "design_cases", _boom)
    resp = client.post("/api/case-design", json=_case_design_request())
    assert resp.status_code == 500
    assert resp.json() == {"error": "case_design_failed"}
    assert "case design exploded" not in resp.text
    assert "case design exploded" in caplog.text


# --- GET /api/boards, GET /api/case-presets --------------------------------


def test_get_boards(client):
    resp = client.get("/api/boards")
    assert resp.status_code == 200
    body = resp.json()
    keys = {board["key"] for board in body["boards"]}
    assert keys == {"e", "b", "c", "eb", "bc"}
    for board in body["boards"]:
        assert {"key", "name", "caliper_mm", "grammage_gsm"} <= board.keys()


def test_get_case_presets(client):
    resp = client.get("/api/case-presets")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["presets"]) == 18
    keys = {preset["key"] for preset in body["presets"]}
    assert "iso-600x400" in keys
    assert "us-12x12x12" in keys


# --- lifespan-owned worker pool (spec §5.2) --------------------------------


def test_pool_enabled_smoke(tmp_path, monkeypatch):
    """The pool-on app (lifespan runs under `TestClient` as a context
    manager) gives an identical result (ignoring timings) to the pool-off
    app for the same request."""
    request_body = _case_design_request()

    monkeypatch.setenv("PALLETOPT_CASEDESIGN_WORKERS", "0")
    serial_app = create_app(tmp_path / "serial.db")
    with TestClient(serial_app, raise_server_exceptions=False) as serial_client:
        serial_resp = serial_client.post("/api/case-design", json=request_body)
    assert serial_resp.status_code == 200

    monkeypatch.setenv("PALLETOPT_CASEDESIGN_WORKERS", "2")
    monkeypatch.setattr(os, "cpu_count", lambda: 2)  # cap the pool at 2 workers for this test
    pooled_app = create_app(tmp_path / "pooled.db")
    with TestClient(pooled_app, raise_server_exceptions=False) as pooled_client:
        pooled_resp = pooled_client.post("/api/case-design", json=request_body)
    assert pooled_resp.status_code == 200

    assert _without_timings(pooled_resp.json()) == _without_timings(serial_resp.json())
