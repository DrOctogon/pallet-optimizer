"""Tests for `POST /api/report.pdf` (design spec §9, §11.2; task-15-brief.md)."""

import base64
import copy
import re
import struct
import zlib

import palletopt_api.routes_solve as routes_solve
import pytest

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
