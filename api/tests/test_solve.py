"""Tests for `POST /api/solve` (design spec §4.3, §6)."""

import time

import palletopt_api.routes_solve as routes_solve


def test_solve_criterion_1_returns_50_cases_per_pallet(client, valid_inputs):
    resp = client.post("/api/solve", json=valid_inputs)
    assert resp.status_code == 200
    body = resp.json()
    assert body["solutions"][0]["cases_per_pallet"] == 50


def test_solve_zero_solutions_is_200(client, valid_inputs):
    valid_inputs["case"]["height_mm"] = 2000
    resp = client.post("/api/solve", json=valid_inputs)
    assert resp.status_code == 200
    body = resp.json()
    assert body["solutions"] == []
    reasons = [entry["reason"] for entry in body["meta"]["infeasible"]]
    assert "CASE_TOO_TALL" in reasons


def test_solve_rejects_unknown_mode(client, valid_inputs):
    """Default FastAPI 422 shape (not our own {"error": ...} dict detail)."""
    valid_inputs["mode"] = "mixed"
    resp = client.post("/api/solve", json=valid_inputs)
    assert resp.status_code == 422
    body = resp.json()
    assert isinstance(body["detail"], list)
    assert any(tuple(entry["loc"]) == ("body", "mode") for entry in body["detail"])


def test_solve_rejects_max_load_height_not_exceeding_pallet_height(client, valid_inputs):
    valid_inputs["constraints"]["max_load_height_mm"] = valid_inputs["pallet"]["height_mm"]
    resp = client.post("/api/solve", json=valid_inputs)
    assert resp.status_code == 422
    locs = [tuple(entry["loc"]) for entry in resp.json()["detail"]]
    assert ("body", "constraints", "max_load_height_mm") in locs


def test_solve_rejects_max_gross_weight_not_exceeding_pallet_weight(client, valid_inputs):
    valid_inputs["constraints"]["max_gross_weight_kg"] = valid_inputs["pallet"]["weight_kg"]
    resp = client.post("/api/solve", json=valid_inputs)
    assert resp.status_code == 422
    locs = [tuple(entry["loc"]) for entry in resp.json()["detail"]]
    assert ("body", "constraints", "max_gross_weight_kg") in locs


def test_solve_failure_500(client, valid_inputs, monkeypatch, caplog):
    def _boom(inputs):
        raise RuntimeError("solver exploded")

    monkeypatch.setattr(routes_solve, "solve", _boom)
    resp = client.post("/api/solve", json=valid_inputs)
    assert resp.status_code == 500
    assert resp.json() == {"error": "solve_failed"}
    assert "solver exploded" not in resp.text


# --- problem-size limits (task F-A, spec §4.3 amendment, commit bb757d6) --


def test_solve_rejects_undersized_case_within_1s(client, valid_inputs):
    """20x15x10 mm on GMA 48x40 (H only) is the whole-branch review's
    original repro (14.4 s unbounded before this fix). It must now be
    rejected as a fast 422, not solved."""
    valid_inputs["case"]["length_mm"] = 20.0
    valid_inputs["case"]["width_mm"] = 15.0
    valid_inputs["case"]["height_mm"] = 10.0
    valid_inputs["case"]["allowed_upright"] = ["H"]
    t0 = time.perf_counter()
    resp = client.post("/api/solve", json=valid_inputs)
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.0, f"expected a fast 422, took {elapsed:.2f}s"
    assert resp.status_code == 422
    body = resp.json()
    detail = body["detail"]
    assert tuple(detail[0]["loc"])[-1] == "case"
    assert "limit" in detail[0]["msg"]


def test_report_rejects_undersized_case_422(client, valid_inputs):
    """`POST /api/report.pdf` re-solves server-side (spec §6), so it must
    be guarded by the same problem-size limits as `/api/solve`."""
    valid_inputs["case"]["length_mm"] = 20.0
    valid_inputs["case"]["width_mm"] = 15.0
    valid_inputs["case"]["height_mm"] = 10.0
    valid_inputs["case"]["allowed_upright"] = ["H"]
    resp = client.post(
        "/api/report.pdf",
        json={
            "project_name": "x",
            "unit_system": "imperial",
            "inputs": valid_inputs,
            "solution_key": "H|two_block|column",
        },
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert tuple(detail[0]["loc"])[-1] == "case"
    assert "limit" in detail[0]["msg"]
