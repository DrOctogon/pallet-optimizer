"""Tests for `POST /api/report.pdf` (design spec §9, §11.2; task-15-brief.md).

Fix round 1 adds coverage for the controller's rendered-page findings:
units inside vector drawings (I1), a dimensioned side elevation (I2),
human solution labels (M1), the '×' convention (M2), and the Layer
A/B-vs-column-stack layout (M3).
"""

import ast
import base64
import copy
import inspect
import re
import struct
import zlib

import palletopt_api.report as report_module
import palletopt_api.routes_solve as routes_solve
import pytest
from palletopt_api.models import ReportRequest
from palletopt_api.report import (
    TIMES,
    build_layer_drawings,
    human_solution_label,
    report_lines,
)
from palletopt_solver import LengthWidth, solve

MEDIABOX_RE = re.compile(rb"/MediaBox \[\s*0 0 ([\d.]+) ([\d.]+)\s*\]")


def _tiny_png() -> bytes:
    """A minimal valid 1x1 RGB PNG, built by hand (no Pillow dependency)."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    signature = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)  # 1x1, 8-bit, RGB
    raw_scanline = b"\x00" + b"\xff\x00\x00"  # filter byte + one red pixel
    idat = zlib.compress(raw_scanline)
    return signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _solve_and_get_key(client, inputs: dict) -> str:
    resp = client.post("/api/solve", json=inputs)
    assert resp.status_code == 200
    body = resp.json()
    assert body["solutions"], "expected at least one solution"
    return body["solutions"][0]["solution_key"]


def _report_request(inputs: dict, solution_key: str, unit_system: str = "imperial", **extra) -> dict:
    req = {
        "project_name": "Acceptance test project",
        "unit_system": unit_system,
        "inputs": inputs,
        "solution_key": solution_key,
    }
    req.update(extra)
    return req


def test_report_valid_imperial_is_letter_pdf(client, valid_inputs):
    key = _solve_and_get_key(client, valid_inputs)
    resp = client.post("/api/report.pdf", json=_report_request(valid_inputs, key, "imperial"))
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == 'attachment; filename="pallet-report.pdf"'
    body = resp.content
    assert body.startswith(b"%PDF-")
    assert b"/Type /Page" in body
    match = MEDIABOX_RE.search(body)
    assert match is not None
    width, height = float(match.group(1)), float(match.group(2))
    assert (width, height) == (612.0, 792.0)


def test_report_valid_metric_is_a4_pdf(client, valid_inputs):
    key = _solve_and_get_key(client, valid_inputs)
    resp = client.post("/api/report.pdf", json=_report_request(valid_inputs, key, "metric"))
    assert resp.status_code == 200
    body = resp.content
    assert body.startswith(b"%PDF-")
    match = MEDIABOX_RE.search(body)
    assert match is not None
    width, height = float(match.group(1)), float(match.group(2))
    assert width == pytest.approx(595.28, abs=0.01)
    assert height == pytest.approx(841.89, abs=0.01)


def test_report_unknown_solution_key_404(client, valid_inputs):
    resp = client.post("/api/report.pdf", json=_report_request(valid_inputs, "H|nonexistent|column"))
    assert resp.status_code == 404
    assert resp.json() == {"error": "unknown_solution_key"}


def test_report_snapshot_bad_base64_422(client, valid_inputs):
    key = _solve_and_get_key(client, valid_inputs)
    req = _report_request(valid_inputs, key, snapshot_png_base64="not-valid-base64!!!")
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 422
    assert resp.json() == {"error": "invalid_snapshot"}


def test_report_snapshot_not_png_422(client, valid_inputs):
    key = _solve_and_get_key(client, valid_inputs)
    not_png_b64 = base64.b64encode(b"this is not a png").decode()
    req = _report_request(valid_inputs, key, snapshot_png_base64=not_png_b64)
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 422
    assert resp.json() == {"error": "invalid_snapshot"}


def test_report_snapshot_too_large_422(client, valid_inputs):
    key = _solve_and_get_key(client, valid_inputs)
    oversized = b"\x89PNG\r\n\x1a\n" + b"\x00" * (5 * 1024 * 1024 + 1)
    big_b64 = base64.b64encode(oversized).decode()
    req = _report_request(valid_inputs, key, snapshot_png_base64=big_b64)
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 422
    assert resp.json() == {"error": "invalid_snapshot"}


def test_report_valid_snapshot_is_200(client, valid_inputs):
    key = _solve_and_get_key(client, valid_inputs)
    png_b64 = base64.b64encode(_tiny_png()).decode()
    req = _report_request(valid_inputs, key, snapshot_png_base64=png_b64)
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")


def test_report_accepts_data_url_prefixed_snapshot(client, valid_inputs):
    key = _solve_and_get_key(client, valid_inputs)
    png_b64 = base64.b64encode(_tiny_png()).decode()
    req = _report_request(valid_inputs, key, snapshot_png_base64=f"data:image/png;base64,{png_b64}")
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 200


def test_report_with_overhang_200(client, valid_inputs):
    """620x510 overhang inputs from T10's `test_overhang_extends_container`."""
    overhang_inputs = copy.deepcopy(valid_inputs)
    overhang_inputs["case"]["length_mm"] = 620
    overhang_inputs["case"]["width_mm"] = 510
    overhang_inputs["constraints"]["max_overhang_mm"] = {"length": 12, "width": 5}
    key = _solve_and_get_key(client, overhang_inputs)
    resp = client.post("/api/report.pdf", json=_report_request(overhang_inputs, key))
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")


def test_report_solve_failure_500(client, valid_inputs, monkeypatch, caplog):
    def _boom(inputs):
        raise RuntimeError("solver exploded")

    monkeypatch.setattr(routes_solve, "solve", _boom)
    resp = client.post("/api/report.pdf", json=_report_request(valid_inputs, "any-key"))
    assert resp.status_code == 500
    assert resp.json() == {"error": "solve_failed"}
    assert "solver exploded" not in resp.text


def test_report_no_project_name_defaults(client, valid_inputs):
    key = _solve_and_get_key(client, valid_inputs)
    req = _report_request(valid_inputs, key)
    del req["project_name"]
    resp = client.post("/api/report.pdf", json=req)
    assert resp.status_code == 200


def _solve_result_and_solution(inputs: dict, unit_system: str = "imperial"):
    """Solve `inputs` directly (bypassing the HTTP layer) and return the
    `(ReportRequest, SolveResult, Solution)` triple `report_lines`/
    `build_report` expect.
    """
    req = ReportRequest(project_name="x", unit_system=unit_system, inputs=inputs, solution_key="")
    result = solve(req.inputs)
    assert result.solutions, "expected at least one solution"
    solution = result.solutions[0]
    return req, result, solution


# --- I1: units + '×' inside drawing text (report_lines pure function) -----


def test_report_lines_imperial_has_no_metric_units(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "imperial")
    lines = report_lines(req, result, solution)
    # Exclude the free-text pallet name line: a pallet's *name* (e.g. "GMA
    # 48x40 in") may legitimately contain unit-like substrings; only the
    # computed/formatted values must obey the unit-display rule.
    text = "\n".join(line for line in lines if not line.startswith("Pallet:"))
    assert " mm" not in text
    assert " kg" not in text


def test_report_lines_metric_has_no_imperial_units(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "metric")
    lines = report_lines(req, result, solution)
    text = "\n".join(line for line in lines if not line.startswith("Pallet:"))
    assert " in" not in text
    assert " lb" not in text


def test_report_lines_uses_times_sign_not_x(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "imperial")
    lines = report_lines(req, result, solution)
    text = "\n".join(lines)
    assert TIMES in text
    assert f"{solution.cases_per_layer}/layer {TIMES} {solution.layers} layers" in text
    # No stray bare ' x ' left over from the old 'L x W x H' convention.
    assert " x " not in text


# --- M1: human solution label + traceable raw key -------------------------


def test_human_solution_label_matches_web_app_dictionaries(valid_inputs):
    _, _, solution = _solve_result_and_solution(valid_inputs, "imperial")
    label = human_solution_label(solution)
    assert "Column" in label or "Two-block" in label or "Pinwheel" in label
    assert "Column stack" in label or "Interlock" in label
    assert f"({solution.upright})" in label


def test_report_lines_contains_human_label_and_key_line(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "imperial")
    lines = report_lines(req, result, solution)
    assert human_solution_label(solution) in lines
    assert f"Key: {solution.solution_key}" in lines


# --- I2: dimensioned side elevation ----------------------------------------


def test_report_lines_has_height_and_length_dimension_labels(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "imperial")
    lines = report_lines(req, result, solution)
    assert any("Load height" in line for line in lines)
    assert any("Pallet height" in line for line in lines)
    assert any("Load length" in line for line in lines)


# --- M3: Layer A/B vs. column-stack layout ---------------------------------


def test_build_layer_drawings_single_for_column_stack(valid_inputs):
    req, _, solution = _solve_result_and_solution(valid_inputs, "imperial")
    assert solution.stack_mode == "column"
    assert solution.layer_b is None
    drawings = build_layer_drawings(solution, req.inputs.pallet, 100, 100)
    assert len(drawings) == 1


def test_build_layer_drawings_two_for_interlock(valid_inputs):
    interlock_inputs = copy.deepcopy(valid_inputs)
    interlock_inputs["case"]["length_mm"] = 620
    interlock_inputs["case"]["width_mm"] = 510
    interlock_inputs["case"]["allowed_upright"] = ["H", "W", "L"]
    interlock_inputs["constraints"]["max_overhang_mm"] = {"length": 12, "width": 5}
    req, result, _ = _solve_result_and_solution(interlock_inputs, "imperial")
    interlock = next((s for s in result.solutions if s.stack_mode == "interlock"), None)
    assert interlock is not None, "fixture expected to produce an interlock solution"
    drawings = build_layer_drawings(interlock, req.inputs.pallet, 100, 100)
    assert len(drawings) == 2
    assert interlock.layer_b is not None
    assert report_lines(req, result, interlock).count("Layer B \u2014 top view") == 1


def test_report_lines_column_stack_shows_note(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "imperial")
    assert solution.stack_mode == "column"
    lines = report_lines(req, result, solution)
    assert "All layers identical (column stack)" in lines
    assert "Layer B \u2014 top view" not in lines


# --- I3: overhang display is clamped to zero (never a sign) ---------------


def test_report_lines_overhang_clamped_imperial(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "imperial")
    clamped = solution.model_copy(update={"overhang_mm": LengthWidth(length=-100.6, width=2.0)})
    lines = report_lines(req, result, clamped)
    overhang_line = next(line for line in lines if line.startswith("Overhang:"))
    assert overhang_line.startswith("Overhang: 0.00 in \u00d7 0.08 in;")
    assert "-" not in overhang_line


def test_report_lines_overhang_clamped_metric(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "metric")
    clamped = solution.model_copy(update={"overhang_mm": LengthWidth(length=-100.6, width=2.0)})
    lines = report_lines(req, result, clamped)
    overhang_line = next(line for line in lines if line.startswith("Overhang:"))
    assert overhang_line.startswith("Overhang: 0.0 mm \u00d7 2.0 mm;")
    assert "-" not in overhang_line


def test_report_lines_overhang_never_negative_when_both_axes_negative(valid_inputs):
    req, result, solution = _solve_result_and_solution(valid_inputs, "imperial")
    clamped = solution.model_copy(update={"overhang_mm": LengthWidth(length=-5.0, width=-0.01)})
    lines = report_lines(req, result, clamped)
    overhang_line = next(line for line in lines if line.startswith("Overhang:"))
    assert "-" not in overhang_line


# --- M4: graphics String() text is at least 7pt -----------------------------


def test_report_dimension_label_strings_are_at_least_7pt(valid_inputs):
    """ReportLab graphics `String`s drawn for the side-elevation dimension
    labels were 5.5pt (illegible in print). Checked at the AST level, same
    rationale as the fontName= check above.
    """
    tree = ast.parse(inspect.getsource(report_module))
    sizes = [
        kw.value.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "String"
        for kw in node.keywords
        if kw.arg == "fontSize" and isinstance(kw.value, ast.Constant)
    ]
    assert sizes, "expected at least one fontSize= on a String() call"
    assert all(size >= 7 for size in sizes), sizes


# --- M5: the raw solution key renders in a monospace font ------------------


def test_report_pdf_declares_courier_font_for_key_value(client, valid_inputs):
    """'|' in Helvetica at small sizes reads like 'l'; the key value must be
    drawn in Courier so pipes stay unambiguous. Font *declarations* (unlike
    reportlab.graphics' always-present Times-Roman resource) only appear in
    the PDF's resource dictionary when a font is actually selected via
    `canvas.setFont`, so this is a reliable usage check.
    """
    key = _solve_and_get_key(client, valid_inputs)
    resp = client.post("/api/report.pdf", json=_report_request(valid_inputs, key, "imperial"))
    assert resp.status_code == 200
    assert b"/Courier" in resp.content


def test_report_strings_all_set_helvetica_font(valid_inputs):
    """ReportLab graphics `String`s default to Times-Roman; every `String(`
    call in report.py must pass `fontName=` explicitly (I1). Checked at the
    source level (AST) since the actual PDF content stream is compressed
    and ReportLab always *declares* a Times-Roman font resource regardless
    of whether it's ever selected — a content-stream string match would be
    a false positive.
    """
    import ast
    import inspect

    import palletopt_api.report as report_module

    tree = ast.parse(inspect.getsource(report_module))
    missing_lines = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "String"
        and not any(kw.arg == "fontName" for kw in node.keywords)
    ]
    assert missing_lines == [], f"String() calls missing fontName=: source lines {missing_lines}"
