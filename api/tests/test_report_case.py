"""Tests for `POST /api/case-design/report.pdf` (design spec §9, §11a;
task-P11-brief.md).

Follows slice 1's `test_report.py` method: PDF *text* is asserted on the
pure line-building function (`case_spec_lines`), the same function
`build_case_report` draws from, so the two can never drift apart — not by
parsing a compressed PDF content stream. The endpoint tests then check
PDF structure (status, content-type, `/MediaBox`) the same way
`test_report.py`'s page-size tests do.
"""

import re

import palletopt_api.routes_casedesign as routes_casedesign
from palletopt_api.models import CaseDesignReportRequest
from palletopt_api.report import TIMES, human_solution_label
from palletopt_api.report_case import COMPRESSION_NOTE, WRAP_DERIVED_NOTE, case_spec_lines, pallet_page_lines
from palletopt_solver import Constraints, Inputs, Pallet, solve

MEDIABOX_RE = re.compile(rb"/MediaBox \[\s*0 0 ([\d.]+) ([\d.]+)\s*\]")


def _case_design_request(style: str = "rsc") -> dict:
    """Fixed-sizing request chosen so exactly one candidate survives with
    arrangement nx=4, ny=3, nz=1 (product 25x20x50mm H-only inside a
    100x60x50mm inside box): `4 × 3 × 1` is the literal arrangement text
    page 1 must show (task-P11-brief.md).
    """
    return {
        "schema_version": 2,
        "mode": "case_design",
        "product": {
            "name": "",
            "length_mm": 25.0,
            "width_mm": 20.0,
            "height_mm": 50.0,
            "weight_kg": 0.5,
            "allowed_upright": ["H"],
        },
        "clearance": {"length_mm": 0.0, "width_mm": 0.0, "height_mm": 0.0},
        "case": {
            "style": style,
            "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
            "allowances": None,
            "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
            "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
            "rounding_mm": 1.0,
            "allowed_upright": ["H"],
        },
        "sizing": {
            "kind": "fixed",
            "basis": "inside",
            "dims_mm": {"length": 100.0, "width": 60.0, "height": 50.0},
        },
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


def _design_one_candidate(client, inputs: dict) -> dict:
    resp = client.post("/api/case-design", json=inputs)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["candidates"]) == 1, "fixture expected to produce exactly one candidate"
    return body["candidates"][0]


def _report_request(inputs: dict, candidate_key: str, unit_system: str = "imperial", **extra) -> dict:
    req = {
        "inputs": inputs,
        "candidate_key": candidate_key,
        "pallet_solution_key": None,
        "unit_system": unit_system,
    }
    req.update(extra)
    return req


# --- page 1: pure text (same method as slice 1's report_lines tests) ------


def test_case_spec_lines_imperial_has_core_fields(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate["candidate_key"], unit_system="imperial"
    )
    lines = case_spec_lines(req, candidate_fixture(candidate))
    text = "\n".join(lines)
    assert "4 \u00d7 3 \u00d7 1" in text
    assert "RSC" in text
    assert "C flute" in text
    assert COMPRESSION_NOTE in lines


def test_case_spec_lines_wrap_style_adds_derived_note(client):
    inputs = _case_design_request(style="wrap")
    candidate = _design_one_candidate(client, inputs)
    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate["candidate_key"], unit_system="imperial"
    )
    lines = case_spec_lines(req, candidate_fixture(candidate))
    assert WRAP_DERIVED_NOTE in lines


def test_case_spec_lines_rsc_style_has_no_derived_note(client):
    inputs = _case_design_request(style="rsc")
    candidate = _design_one_candidate(client, inputs)
    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate["candidate_key"], unit_system="imperial"
    )
    lines = case_spec_lines(req, candidate_fixture(candidate))
    assert WRAP_DERIVED_NOTE not in lines


def test_case_spec_lines_imperial_has_no_metric_units(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate["candidate_key"], unit_system="imperial"
    )
    lines = case_spec_lines(req, candidate_fixture(candidate))
    text = "\n".join(lines)
    assert " mm" not in text
    assert " kg" not in text


def test_case_spec_lines_metric_has_no_imperial_units(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate["candidate_key"], unit_system="metric"
    )
    lines = case_spec_lines(req, candidate_fixture(candidate))
    text = "\n".join(lines)
    assert " in" not in text
    assert " lb" not in text


# --- controller finding: per-unit weights readable, not "0.0 lb"/"0.0 kg" --


def test_board_per_unit_weight_imperial_shows_ounces_not_zero_lb(client):
    """Commit-level PDF bug: 'Board per unit: 5.51 in\u00b2; 0.0 lb' hides a
    gram-scale weight behind one-decimal lb. Per-unit weights must render
    in oz (2dp) for imperial so a few grams isn't rounded to zero."""
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate["candidate_key"], unit_system="imperial"
    )
    lines = case_spec_lines(req, candidate_fixture(candidate))
    board_per_unit_line = next(line for line in lines if line.startswith("Board per unit:"))
    assert "0.0 lb" not in board_per_unit_line
    assert re.search(r"\d+\.\d{2} oz$", board_per_unit_line), board_per_unit_line


def test_board_per_unit_weight_metric_shows_grams_not_zero_kg(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate["candidate_key"], unit_system="metric"
    )
    lines = case_spec_lines(req, candidate_fixture(candidate))
    board_per_unit_line = next(line for line in lines if line.startswith("Board per unit:"))
    assert "0.0 kg" not in board_per_unit_line
    assert re.search(r"\d+\.\d g$", board_per_unit_line), board_per_unit_line


# --- page 2: pallet page is "the slice 1 pallet page" (task-P11-brief.md,
# fix round 1) -------------------------------------------------------------


def _solve_pallet_solution(inputs: dict, candidate: dict, pallet_solution_key: str | None):
    """Mirror `routes_casedesign.py`'s re-solve: build the slice 1 `Inputs`
    from the candidate's `pallet_case` + the request's pallet/constraints,
    `solve()` it, then pick the solution by `pallet_solution_key` (or the
    best one when `None`) — the same logic the endpoint uses to choose what
    page 2 draws. Returns `(pallet, solution)` for `pallet_page_lines`.
    """
    candidate_model = candidate_fixture(candidate)
    pallet_inputs = Inputs(
        schema_version=1,
        mode="single_sku_case",
        case=candidate_model.pallet_case,
        pallet=Pallet.model_validate(inputs["pallet"]),
        constraints=Constraints.model_validate(inputs["constraints"]),
    )
    pallet_result = solve(pallet_inputs)
    assert pallet_result.solutions, "fixture expected to produce at least one pallet solution"
    if pallet_solution_key is not None:
        solution = next(s for s in pallet_result.solutions if s.solution_key == pallet_solution_key)
    else:
        solution = pallet_result.solutions[0]
    return pallet_inputs.pallet, solution


def _assert_is_slice1_pallet_page(pallet, solution, unit_system: str) -> None:
    """Spec §9 / task-P11-brief.md: page 2 "contains the slice 1 pallet
    page" for the chosen solution — asserted the same way slice 1's
    `test_report.py` checks `report_lines` (the family label via
    `human_solution_label`, and the literal cases-per-layer x layers line).
    """
    lines = pallet_page_lines(pallet, solution, unit_system)
    text = "\n".join(lines)
    assert human_solution_label(solution) in text
    assert f"({solution.cases_per_layer}/layer {TIMES} {solution.layers} layers)" in text


def test_case_design_report_page2_is_slice1_pallet_page_explicit_key(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    pallet_solution_key = candidate["pallet"]["solution_key"]
    pallet, solution = _solve_pallet_solution(inputs, candidate, pallet_solution_key)
    assert solution.solution_key == pallet_solution_key
    _assert_is_slice1_pallet_page(pallet, solution, "imperial")


def test_case_design_report_page2_is_slice1_pallet_page_null_key(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    pallet, solution = _solve_pallet_solution(inputs, candidate, None)
    _assert_is_slice1_pallet_page(pallet, solution, "imperial")


# --- endpoint: PDF structure -----------------------------------------------


def test_case_design_report_imperial_is_letter_pdf(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    resp = client.post(
        "/api/case-design/report.pdf", json=_report_request(inputs, candidate["candidate_key"], "imperial")
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == 'attachment; filename="case-design-report.pdf"'
    body = resp.content
    assert body.startswith(b"%PDF-")
    match = MEDIABOX_RE.search(body)
    assert match is not None
    width, height = float(match.group(1)), float(match.group(2))
    assert (width, height) == (612.0, 792.0)


def test_case_design_report_metric_is_a4_pdf(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    resp = client.post(
        "/api/case-design/report.pdf", json=_report_request(inputs, candidate["candidate_key"], "metric")
    )
    assert resp.status_code == 200
    body = resp.content
    assert body.startswith(b"%PDF-")
    match = MEDIABOX_RE.search(body)
    assert match is not None
    width, height = float(match.group(1)), float(match.group(2))
    assert width == 595.28 or round(width, 2) == 595.28
    assert round(height, 2) == 841.89


def test_case_design_report_unknown_candidate_key_404(client):
    inputs = _case_design_request()
    resp = client.post(
        "/api/case-design/report.pdf", json=_report_request(inputs, "does-not-exist", "imperial")
    )
    assert resp.status_code == 404
    assert resp.json() == {"error": "candidate_not_found"}


def test_case_design_report_explicit_pallet_solution_key_200(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    req = _report_request(
        inputs,
        candidate["candidate_key"],
        "imperial",
        pallet_solution_key=candidate["pallet"]["solution_key"],
    )
    resp = client.post("/api/case-design/report.pdf", json=req)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")


def test_case_design_report_unknown_pallet_solution_key_404(client):
    inputs = _case_design_request()
    candidate = _design_one_candidate(client, inputs)
    req = _report_request(
        inputs, candidate["candidate_key"], "imperial", pallet_solution_key="H|nonexistent|column"
    )
    resp = client.post("/api/case-design/report.pdf", json=req)
    assert resp.status_code == 404
    assert resp.json() == {"error": "pallet_solution_not_found"}


def test_case_design_report_500_on_case_design_failure(client, monkeypatch, caplog):
    def _boom(inputs, *, executor=None):
        raise RuntimeError("case design exploded")

    monkeypatch.setattr(routes_casedesign, "design_cases", _boom)
    inputs = _case_design_request()
    resp = client.post("/api/case-design/report.pdf", json=_report_request(inputs, "any-key", "imperial"))
    assert resp.status_code == 500
    assert resp.json() == {"error": "case_design_failed"}
    assert "case design exploded" not in resp.text


# --- helper: turn the API's JSON candidate back into the solver model -----


def candidate_fixture(candidate_json: dict):
    from palletopt_solver.casedesign.models import Candidate

    return Candidate.model_validate(candidate_json)
