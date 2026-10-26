"""Tests for the vehicle PDF page (design spec §10; task-A4-brief.md) and
the R13 integration fix: `ReportRequest`/`CaseDesignReportRequest` accept
`vehicle_load` (the web client already sends it, commit f342675).

Follows this repo's PDF-testing convention (`test_report.py`,
`test_report_case.py`): PDF *text* is asserted on the pure line-building
function (`vehicle_page_lines`/`case_spec_lines`), the same functions the
drawers call, never by parsing a compressed PDF content stream.

The frozen-behaviour check (v1/v2 PDF text unchanged without
`vehicle_load`, against commit 00a076d) is run as a scratch script, not
here — see task-A4-report.md for the command and output; it needs a
temporary `git worktree` of that commit, which is slow/fragile to repeat
on every test run.
"""

import copy
import re

from palletopt_api.models import CaseDesignReportRequest, VehicleSettings
from palletopt_api.report_case import case_spec_lines
from palletopt_api.report_vehicle import (
    AXLE_NOTE,
    PLAN_CAPTION,
    build_unit_load,
    vehicle_page_lines,
)
from palletopt_solver import Pallet, Solution
from palletopt_solver.vehicle import VEHICLE_PRESETS, UnitLoad, VehicleLoadInputs, load_vehicle

GMA = (1219.2, 1016.0)


def _vehicle_settings(*, gap_mm: float = 0.0, allow_rotation: bool = True) -> VehicleSettings:
    vehicle = next(v for v in VEHICLE_PRESETS if v.key == "us-53-van")
    return VehicleSettings(
        vehicle=vehicle, gap_mm=gap_mm, allow_rotation=allow_rotation, rank_by_vehicle=False
    )


def _starter_unit_load(key: str = "gma") -> UnitLoad:
    """The spec §6.6 / §9 worked example: 50 cases per GMA pallet, gross
    520.72 kg — gives 30 in the 53' van, floor-limited, all turned.
    """
    return UnitLoad(
        key=key, length_mm=GMA[0], width_mm=GMA[1], height_mm=1524.0, gross_weight_kg=520.72, units=50
    )


def _vehicle_result(settings: VehicleSettings, unit_load: UnitLoad):
    inputs = VehicleLoadInputs(
        schema_version=1,
        mode="vehicle_load",
        vehicle=settings.vehicle,
        loads=[unit_load],
        gap_mm=settings.gap_mm,
        allow_rotation=settings.allow_rotation,
    )
    return load_vehicle(inputs)


# --- vehicle_page_lines: pure text (same method as slice 1's report_lines) -


def test_vehicle_page_lines_has_required_content():
    settings = _vehicle_settings()
    unit_load = _starter_unit_load()
    result = _vehicle_result(settings, unit_load)
    lines = vehicle_page_lines(result, unit_load, settings, "imperial")
    text = "\n".join(lines)
    assert "30" in text
    assert "53' dry van" in text
    assert "limited by floor" in text
    # §10 (verbatim, task-A4-brief.md): the fixed axle-loads line, pinned
    # as a literal (not via the `AXLE_NOTE` constant) so this test can't
    # pass trivially if that constant's text itself regresses.
    assert "Weight distribution and axle loads: not assessed (planned for a later phase)" in lines
    assert AXLE_NOTE in lines
    assert PLAN_CAPTION in lines


def test_vehicle_page_lines_imperial_has_no_metric_units():
    settings = _vehicle_settings()
    unit_load = _starter_unit_load()
    result = _vehicle_result(settings, unit_load)
    lines = vehicle_page_lines(result, unit_load, settings, "imperial")
    text = "\n".join(lines)
    assert " mm" not in text
    assert " kg" not in text


def test_vehicle_page_lines_metric_has_no_imperial_units():
    settings = _vehicle_settings()
    unit_load = _starter_unit_load()
    result = _vehicle_result(settings, unit_load)
    lines = vehicle_page_lines(result, unit_load, settings, "metric")
    text = "\n".join(lines)
    assert " in" not in text
    assert " lb" not in text


def test_vehicle_page_lines_shows_gap_and_rotation_settings():
    settings = _vehicle_settings(gap_mm=25.0, allow_rotation=False)
    unit_load = _starter_unit_load()
    result = _vehicle_result(settings, unit_load)
    lines = vehicle_page_lines(result, unit_load, settings, "metric")
    text = "\n".join(lines)
    assert "Rotation: off" in text
    assert any(line.startswith("Gap:") for line in lines)


def test_vehicle_page_lines_count_zero_shows_reason_not_crash():
    """A load too tall for the vehicle (height check, §6.4 step 1): count 0,
    no layout — `vehicle_page_lines` must still produce text, not crash on
    a null `layout_key`.
    """
    settings = _vehicle_settings()
    too_tall = UnitLoad(
        key="tall", length_mm=1000.0, width_mm=1000.0, height_mm=3000.0, gross_weight_kg=10.0, units=1
    )
    result = _vehicle_result(settings, too_tall)
    lines = vehicle_page_lines(result, too_tall, settings, "imperial")
    assert any("0 pallets" in line for line in lines)
    assert AXLE_NOTE in lines


# --- build_unit_load: spec §6.1 "Unit-load footprint" ----------------------


def test_build_unit_load_takes_max_of_pallet_and_load_footprint():
    pallet = Pallet(name="p", length_mm=1219.2, width_mm=1016.0, height_mm=152.4, weight_kg=21.8)
    solution = Solution(
        solution_key="k",
        upright="H",
        family="column",
        stack_mode="column",
        proven_optimal=True,
        cases_per_layer=10,
        layers=5,
        cases_per_pallet=50,
        load_length_mm=1300.0,  # overhangs the pallet on this axis
        load_width_mm=900.0,  # smaller than the pallet on this axis
        load_height_mm=700.0,
        gross_weight_kg=520.72,
        layer_a=[],
        layer_b=None,
        interlock_transform=None,
        bridging_ratio=0.0,
        layer_upper_bound=10,
        layer_sequence=["A"] * 5,
        overhang_mm={"length": 40.4, "width": 0.0},
        underhang_mm={"length": 0.0, "width": 58.0},
        area_efficiency=0.9,
        cube_efficiency=0.9,
        limiting_factor="height",
    )
    unit_load = build_unit_load("pallet", pallet, solution, 50)
    assert unit_load.length_mm == 1300.0  # load's footprint wins (overhangs)
    assert unit_load.width_mm == 1016.0  # pallet's footprint wins (narrower load)
    assert unit_load.height_mm == 700.0
    assert unit_load.gross_weight_kg == 520.72
    assert unit_load.units == 50


# --- R13: ReportRequest/CaseDesignReportRequest accept vehicle_load --------
#
# Request bodies mirror the exact shapes `web/src/lib/api.ts`'s `ReportRequest`
# (~lines 130-137) and `web/src/lib/caseApi.ts`'s `CaseReportRequest` (~line 59)
# send: `{..., vehicle_load?: VehicleSettings | null}`.


def _preset_vehicle_dict(key: str) -> dict:
    return next(v for v in VEHICLE_PRESETS if v.key == key).model_dump(mode="json")


def _vehicle_settings_dict(
    *, gap_mm: float = 0.0, allow_rotation: bool = True, rank_by_vehicle: bool = False
) -> dict:
    return {
        "vehicle": _preset_vehicle_dict("us-53-van"),
        "gap_mm": gap_mm,
        "allow_rotation": allow_rotation,
        "rank_by_vehicle": rank_by_vehicle,
    }


def _v1_inputs() -> dict:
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


def test_report_request_shape_accepts_vehicle_load_null(client):
    inputs = _v1_inputs()
    resp = client.post("/api/solve", json=inputs)
    assert resp.status_code == 200
    solution_key = resp.json()["solutions"][0]["solution_key"]

    req = {
        "project_name": "Acceptance test project",
        "unit_system": "imperial",
        "inputs": inputs,
        "solution_key": solution_key,
        "vehicle_load": None,
    }
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF-")


def test_report_request_shape_accepts_vehicle_load_set(client):
    inputs = _v1_inputs()
    resp = client.post("/api/solve", json=inputs)
    assert resp.status_code == 200
    solution_key = resp.json()["solutions"][0]["solution_key"]

    req = {
        "project_name": "Acceptance test project",
        "unit_system": "imperial",
        "inputs": inputs,
        "solution_key": solution_key,
        "vehicle_load": _vehicle_settings_dict(),
    }
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")
    # A vehicle page was appended: more than one page in the PDF.
    assert resp.content.count(b"/Type /Page") >= 2


def _v2_case_design_request() -> dict:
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
            "style": "rsc",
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


def _v3_case_design_request_with_inner(
    board_key: str = "sbs-18", board_name: str = "SBS 18 pt", derived: bool = False
) -> dict:
    data = copy.deepcopy(_v2_case_design_request())
    data["schema_version"] = 3
    data["sizing"] = {"kind": "search", "counts": [4]}
    data["inner"] = {
        "style": "rte",
        "board": {
            "key": board_key,
            "name": board_name,
            "caliper_mm": 0.457,
            "grammage_gsm": 396.0,
            "derived": derived,
        },
        "blank": {"glue_mm": 15.0, "tuck_mm": 15.0},
        "clearance_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
        "allowed_upright": ["H", "W", "L"],
        "sizing": {"kind": "designed", "units_per_inner": [6]},
    }
    return data


def _case_report_request(inputs: dict, candidate_key: str, **extra) -> dict:
    req = {
        "inputs": inputs,
        "candidate_key": candidate_key,
        "pallet_solution_key": None,
        "unit_system": "imperial",
    }
    req.update(extra)
    return req


def test_case_report_request_shape_accepts_vehicle_load_null(client):
    inputs = _v2_case_design_request()
    design_resp = client.post("/api/case-design", json=inputs)
    assert design_resp.status_code == 200
    candidate_key = design_resp.json()["candidates"][0]["candidate_key"]

    req = _case_report_request(inputs, candidate_key, vehicle_load=None)
    resp = client.post("/api/case-design/report.pdf", json=req)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF-")


def test_case_report_request_shape_accepts_vehicle_load_set(client):
    inputs = _v2_case_design_request()
    design_resp = client.post("/api/case-design", json=inputs)
    assert design_resp.status_code == 200
    candidate_key = design_resp.json()["candidates"][0]["candidate_key"]

    req = _case_report_request(inputs, candidate_key, vehicle_load=_vehicle_settings_dict())
    resp = client.post("/api/case-design/report.pdf", json=req)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")
    assert resp.content.count(b"/Type /Page") >= 3  # case spec + pallet + vehicle


def test_case_report_accepts_v3_inputs_with_inner_and_vehicle_load(client):
    """R13 + task-A4-brief.md: the case-design report must accept v3
    inputs with an inner (and draw the inner block), not just v2.
    """
    inputs = _v3_case_design_request_with_inner()
    design_resp = client.post("/api/case-design", json=inputs)
    assert design_resp.status_code == 200
    body = design_resp.json()
    assert body["schema_version"] == 3
    assert body["candidates"], "expected at least one v3 candidate with an inner"
    candidate_key = body["candidates"][0]["candidate_key"]
    assert body["candidates"][0]["inner"] is not None

    req = _case_report_request(inputs, candidate_key, vehicle_load=_vehicle_settings_dict())
    resp = client.post("/api/case-design/report.pdf", json=req)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")
    assert resp.content.count(b"/Type /Page") >= 3


# --- §10 inner block on the case-design report's page 1 --------------------


def test_case_spec_lines_with_inner_contains_board_and_units_per_inner(client):
    inputs = _v3_case_design_request_with_inner(board_key="sbs-18", board_name="SBS 18 pt", derived=False)
    resp = client.post("/api/case-design", json=inputs)
    assert resp.status_code == 200
    candidate_json = resp.json()["candidates"][0]
    assert candidate_json["inner"] is not None

    from palletopt_solver.innerdesign import CandidateV3

    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate_json["candidate_key"], unit_system="imperial"
    )
    candidate = CandidateV3.model_validate(candidate_json)
    lines = case_spec_lines(req, candidate)
    text = "\n".join(lines)
    assert "SBS 18 pt" in text
    assert "Units per inner" in text
    assert "Inner carton" in lines


def test_case_spec_lines_with_derived_inner_board_shows_derived_note(client):
    inputs = _v3_case_design_request_with_inner(
        board_key="fbb-18", board_name="Folding boxboard 18 pt", derived=True
    )
    resp = client.post("/api/case-design", json=inputs)
    assert resp.status_code == 200
    candidate_json = resp.json()["candidates"][0]
    assert candidate_json["inner"] is not None

    from palletopt_solver.innerdesign import CandidateV3

    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate_json["candidate_key"], unit_system="imperial"
    )
    candidate = CandidateV3.model_validate(candidate_json)
    lines = case_spec_lines(req, candidate)
    text = "\n".join(lines)
    assert "derived" in text.lower()


def test_case_spec_lines_without_inner_has_no_inner_block(client):
    inputs = _v2_case_design_request()
    resp = client.post("/api/case-design", json=inputs)
    assert resp.status_code == 200
    candidate_json = resp.json()["candidates"][0]

    from palletopt_solver.casedesign.models import Candidate

    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate_json["candidate_key"], unit_system="imperial"
    )
    candidate = Candidate.model_validate(candidate_json)
    lines = case_spec_lines(req, candidate)
    assert "Inner carton" not in lines


# --- controller finding: inner's per-unit weight readable, not "0.0 lb" ----


# --- final-review-api.md Critical: oversized unit load must 422, not 500 -


def _tall_v1_inputs() -> dict:
    # Pallet height 152.4 mm + case height 5,000 mm = load_height_mm 5,152.4,
    # over the 4,500 mm vehicle-load height bound.
    data = copy.deepcopy(_v1_inputs())
    data["case"]["height_mm"] = 5000.0
    data["case"]["weight_kg"] = 10.0
    data["constraints"]["max_load_height_mm"] = 5300.0
    data["constraints"]["max_layers"] = 1
    return data


def _boundary_v1_inputs() -> dict:
    # Pallet height 152.4 mm + case height 4,347.6 mm = load_height_mm
    # exactly 4,500 mm; pallet/case length exactly 5,000 mm: both at the
    # `UnitLoad` bounds, so this must still succeed (inclusive bounds).
    data = copy.deepcopy(_v1_inputs())
    data["pallet"]["length_mm"] = 5000.0
    data["case"]["length_mm"] = 5000.0
    data["case"]["height_mm"] = 4347.6
    data["case"]["weight_kg"] = 10.0
    data["constraints"]["max_load_height_mm"] = 4500.0
    data["constraints"]["max_layers"] = 1
    return data


def test_report_oversized_footprint_returns_422_not_500(client):
    inputs = copy.deepcopy(_v1_inputs())
    inputs["pallet"]["length_mm"] = 6000.0
    resp = client.post("/api/solve", json=inputs)
    assert resp.status_code == 200
    solution_key = resp.json()["solutions"][0]["solution_key"]

    req = {
        "project_name": "p",
        "unit_system": "metric",
        "inputs": inputs,
        "solution_key": solution_key,
        "vehicle_load": _vehicle_settings_dict(),
    }
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail[0]["loc"] == ["body", "vehicle_load"]
    assert "6,000" in detail[0]["msg"]
    assert "1,016" in detail[0]["msg"]
    assert (
        "vehicle loading supports 300\u20135,000 mm on each side and up to 4,500 mm tall" in detail[0]["msg"]
    )


def test_report_too_tall_load_returns_422_not_500(client):
    inputs = _tall_v1_inputs()
    resp = client.post("/api/solve", json=inputs)
    assert resp.status_code == 200
    solution_key = resp.json()["solutions"][0]["solution_key"]

    req = {
        "project_name": "p",
        "unit_system": "metric",
        "inputs": inputs,
        "solution_key": solution_key,
        "vehicle_load": _vehicle_settings_dict(),
    }
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail[0]["loc"] == ["body", "vehicle_load"]
    assert "5,000" in detail[0]["msg"]
    assert (
        "vehicle loading supports 300\u20135,000 mm on each side and up to 4,500 mm tall" in detail[0]["msg"]
    )


def test_report_boundary_footprint_and_height_succeeds(client):
    inputs = _boundary_v1_inputs()
    resp = client.post("/api/solve", json=inputs)
    assert resp.status_code == 200
    solution_key = resp.json()["solutions"][0]["solution_key"]

    req = {
        "project_name": "p",
        "unit_system": "metric",
        "inputs": inputs,
        "solution_key": solution_key,
        "vehicle_load": _vehicle_settings_dict(),
    }
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")


def _oversized_v2_case_design_request() -> dict:
    """A legal v2 request whose solved pallet footprint exceeds 5,000 mm:
    a 5,900 mm pallet with a case (and product) big enough that the
    pallet-floor grid stays small (so `check_problem_size` doesn't itself
    reject it as `PALLET_PROBLEM_TOO_LARGE`, which a tiny product/case on
    a 5,900 mm pallet would trigger before ever reaching the vehicle-load
    bounds check under test here).
    """
    data = copy.deepcopy(_v2_case_design_request())
    data["product"] = {
        "name": "",
        "length_mm": 1000.0,
        "width_mm": 800.0,
        "height_mm": 400.0,
        "weight_kg": 5.0,
        "allowed_upright": ["H"],
    }
    data["sizing"] = {
        "kind": "fixed",
        "basis": "inside",
        "dims_mm": {"length": 1000.0, "width": 800.0, "height": 400.0},
    }
    data["pallet"]["length_mm"] = 5900.0
    return data


def test_case_report_oversized_footprint_returns_422_not_500(client):
    inputs = _oversized_v2_case_design_request()
    design_resp = client.post("/api/case-design", json=inputs)
    assert design_resp.status_code == 200
    candidate_key = design_resp.json()["candidates"][0]["candidate_key"]

    req = _case_report_request(inputs, candidate_key, vehicle_load=_vehicle_settings_dict())
    resp = client.post("/api/case-design/report.pdf", json=req)
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail[0]["loc"] == ["body", "vehicle_load"]
    assert "5,900" in detail[0]["msg"]
    assert (
        "vehicle loading supports 300\u20135,000 mm on each side and up to 4,500 mm tall" in detail[0]["msg"]
    )


def test_report_endpoint_monkeypatched_vehicle_solve_failure_returns_controlled_error(client, monkeypatch):
    import palletopt_api.routes_solve as routes_solve

    def _boom(settings, unit_load, *, executor=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(routes_solve, "solve_vehicle_for_report", _boom)

    inputs = _v1_inputs()
    resp = client.post("/api/solve", json=inputs)
    assert resp.status_code == 200
    solution_key = resp.json()["solutions"][0]["solution_key"]

    req = {
        "project_name": "p",
        "unit_system": "imperial",
        "inputs": inputs,
        "solution_key": solution_key,
        "vehicle_load": _vehicle_settings_dict(),
    }
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 500
    assert resp.json() == {"error": "solve_failed"}


def test_case_report_endpoint_monkeypatched_vehicle_solve_failure_returns_controlled_error(
    client, monkeypatch
):
    import palletopt_api.routes_casedesign as routes_casedesign

    def _boom(settings, unit_load, *, executor=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(routes_casedesign, "solve_vehicle_for_report", _boom)

    inputs = _v2_case_design_request()
    design_resp = client.post("/api/case-design", json=inputs)
    assert design_resp.status_code == 200
    candidate_key = design_resp.json()["candidates"][0]["candidate_key"]

    req = _case_report_request(inputs, candidate_key, vehicle_load=_vehicle_settings_dict())
    resp = client.post("/api/case-design/report.pdf", json=req)
    assert resp.status_code == 500
    assert resp.json() == {"error": "report_failed"}


def test_paperboard_per_unit_weight_imperial_shows_ounces_not_zero_lb(client):
    """Same bug as `report_case.py`'s outer board-per-unit line, for the
    inner block's 'Paperboard per unit' line."""
    inputs = _v3_case_design_request_with_inner(board_key="sbs-18", board_name="SBS 18 pt", derived=False)
    resp = client.post("/api/case-design", json=inputs)
    assert resp.status_code == 200
    candidate_json = resp.json()["candidates"][0]

    from palletopt_solver.innerdesign import CandidateV3

    req = CaseDesignReportRequest(
        inputs=inputs, candidate_key=candidate_json["candidate_key"], unit_system="imperial"
    )
    candidate = CandidateV3.model_validate(candidate_json)
    lines = case_spec_lines(req, candidate)
    paperboard_line = next(line for line in lines if line.startswith("Paperboard per unit:"))
    assert "0.0 lb" not in paperboard_line
    assert re.search(r"\d+\.\d{2} oz$", paperboard_line), paperboard_line
