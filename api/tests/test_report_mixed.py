"""Tests for `POST /api/mixed-pallet/report.pdf` (design spec §9, §6
report row, P-I6, A-I7; task A2).

Follows `test_report_case.py`'s method: PDF *text* is asserted on the
pure line-building functions in `report_mixed.py` (the same functions
`build_mixed_report` draws from), never by parsing a compressed PDF
content stream. Structural PDF checks (status, content-type,
`/MediaBox`, page counts via `/Type /Page` occurrences) run against the
real endpoint, the same way `test_report.py`/`test_report_vehicle.py` do.

The 61-build case monkeypatches `routes_mixed.run_mixed` to return a
synthetic `MixedPalletResult` directly, rather than building a real
61-distinct-SKU order through the solver: R5 says keep test orders
small and run one pytest process at a time, and a page-count test only
needs the *shape* of the result (61 one-layer, one-placement builds),
never a real solve.
"""

import re

import palletopt_api.main as api_main
import palletopt_api.routes_mixed as routes_mixed
from palletopt_api.report_mixed import (
    FOOTER_NOTE,
    MAX_BUILD_PAGES,
    build_header_lines,
    layer_detail_line,
    over_60_note,
    pallet_lines,
    select_builds,
    sku_row_text,
    summary_lines,
    unplaceable_lines,
)
from palletopt_solver.mixed import (
    LowerBound,
    MixedMeta,
    MixedPalletResult,
    MixedSummary,
)
from palletopt_solver.mixed.limits import MixedLimitError
from palletopt_solver.mixed.models import MixedLayer, MixedPlacement, PalletBuild, SkuCount

MEDIABOX_RE = re.compile(rb"/MediaBox \[\s*0 0 ([\d.]+) ([\d.]+)\s*\]")

GMA_PALLET = {
    "name": "GMA 48x40 in",
    "length_mm": 1219.2,
    "width_mm": 1016.0,
    "height_mm": 150.0,
    "weight_kg": 25.0,
}
GMA_CONSTRAINTS = {"max_load_height_mm": 1524.0, "max_gross_weight_kg": 1500.0, "min_support_frac": 0.75}


def _sku(sku_id: str, **overrides) -> dict:
    base = {
        "sku_id": sku_id,
        "name": None,
        "length_mm": 400.0,
        "width_mm": 300.0,
        "height_mm": 250.0,
        "weight_kg": 10.0,
        "qty": 4,
        "allowed_upright": ["H"],
        "max_load_on_top_kg": None,
        "top_only": False,
    }
    base.update(overrides)
    return base


def _mixed_inputs(skus: list[dict] | None = None, **overrides) -> dict:
    """Criterion 3's X, Y (mixing saves a pallet; both upright H) -- same
    fixture as `test_mixed_api.py`'s `_mixed_inputs`.
    """
    body = {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "skus": skus
        if skus is not None
        else [
            _sku("X", weight_kg=10.0, qty=4),
            _sku("Y", weight_kg=8.0, qty=4),
        ],
        "pallet": GMA_PALLET,
        "constraints": GMA_CONSTRAINTS,
    }
    body.update(overrides)
    return body


def _report_request(inputs: dict, unit_system: str = "imperial", **extra) -> dict:
    req = {"inputs": inputs, "unit_system": unit_system}
    req.update(extra)
    return req


# --- synthetic result builders (fast, no real solve) -----------------


def _one_layer_build(build_id: str, sku_id: str = "A") -> PalletBuild:
    placement = MixedPlacement(
        sku_id=sku_id,
        x_mm=0.0,
        y_mm=0.0,
        z_mm=0.0,
        dx_mm=400.0,
        dy_mm=300.0,
        dz_mm=250.0,
        upright="H",
        build_order=1,
    )
    layer = MixedLayer(
        index=0, kind="full", z_mm=0.0, height_mm=250.0, weight_kg=10.0, placements=[placement]
    )
    return PalletBuild(
        build_id=build_id,
        copies=1,
        load_height_mm=400.0,
        gross_weight_kg=35.0,
        sku_counts=[SkuCount(sku_id=sku_id, cases=1)],
        layers=[layer],
    )


def _synthetic_result(builds: list[PalletBuild], *, unplaceable: list | None = None) -> MixedPalletResult:
    return MixedPalletResult(
        schema_version=4,
        mode="mixed_pallet",
        summary=MixedSummary(
            pallets=sum(b.copies for b in builds),
            builds=len(builds),
            cases=sum(len(layer.placements) * b.copies for b in builds for layer in b.layers),
            lower_bound=LowerBound(volume=1, weight=1, value=1),
            volume_used_frac=0.5,
            full_layers=len(builds),
            mixed_layers=0,
            strategy="mixed",
            plan="mixed",
            top_only_pallets=0,
        ),
        builds=builds,
        sku_totals=[],
        unplaceable=unplaceable or [],
        meta=MixedMeta(timings_ms={"total": 0.0}, pool_degraded=False, plans_tried=[]),
    )


def _patch_run_mixed(monkeypatch, result: MixedPalletResult) -> None:
    monkeypatch.setattr(routes_mixed, "run_mixed", lambda app, inputs: result)


# --- pure text functions (never drift from what's drawn) --------------


def test_pallet_lines_imperial_has_no_metric_units():
    from palletopt_solver.mixed import MixedPalletInputs

    inputs = MixedPalletInputs.model_validate(_mixed_inputs())
    lines = pallet_lines(inputs, "imperial")
    # Exclude the "Pallet:" line: a pallet's free-text *name* (e.g.
    # "GMA 48x40 in") may legitimately contain unit-like substrings
    # (same exclusion `test_report.py` makes for slice 1's report_lines).
    text = "\n".join(line for line in lines if not line.startswith("Pallet:"))
    assert " mm" not in text
    assert " kg" not in text
    assert "lb" in text


def test_pallet_lines_metric_has_no_imperial_units():
    from palletopt_solver.mixed import MixedPalletInputs

    inputs = MixedPalletInputs.model_validate(_mixed_inputs())
    lines = pallet_lines(inputs, "metric")
    text = "\n".join(line for line in lines if not line.startswith("Pallet:"))
    assert " in" not in text
    assert " lb" not in text
    assert "mm" in text
    assert "kg" in text


def test_sku_row_text_has_id_qty_and_orientation():
    from palletopt_solver.mixed import MixedSku

    sku = MixedSku.model_validate(_sku("X", qty=4, max_load_on_top_kg=12.0, top_only=True))
    row = sku_row_text(sku, "metric")
    assert "X" in row
    assert "qty 4" in row
    assert "H" in row
    assert "top only Yes" in row
    assert "max on top" in row


def test_sku_row_text_no_limit_when_max_on_top_is_none():
    from palletopt_solver.mixed import MixedSku

    sku = MixedSku.model_validate(_sku("Y", max_load_on_top_kg=None))
    row = sku_row_text(sku, "metric")
    assert "No limit" in row
    assert "top only No" in row


def test_summary_lines_mentions_pallets_builds_and_cases():
    result = _synthetic_result([_one_layer_build("B1")])
    lines = summary_lines(result, "metric")
    text = "\n".join(lines)
    assert "1 pallets" in text
    assert "1 builds" in text
    assert "1 cases" in text


def test_summary_lines_separate_strategy_says_mixing_didnt_help():
    result = _synthetic_result([_one_layer_build("B1")])
    separate = result.model_copy(
        update={"summary": result.summary.model_copy(update={"strategy": "separate"})}
    )
    lines = summary_lines(separate, "metric")
    assert any("didn't save a pallet" in line for line in lines)


def test_unplaceable_lines_none_when_empty():
    result = _synthetic_result([_one_layer_build("B1")])
    assert unplaceable_lines(result, "metric") == ["Unplaceable SKUs: none"]


def test_unplaceable_lines_lists_reason_and_qty():
    from palletopt_solver.mixed.models import UnplaceableSku

    result = _synthetic_result(
        [_one_layer_build("B1")],
        unplaceable=[
            UnplaceableSku(sku_id="Z", qty=5, reason="TOO_HEAVY", detail="case + pallet exceeds max gross")
        ],
    )
    lines = unplaceable_lines(result, "metric")
    text = "\n".join(lines)
    assert "Z" in text
    assert "qty 5" in text
    assert "TOO_HEAVY" in text


def test_build_header_lines_has_id_copies_height_gross():
    build = _one_layer_build("B3")
    lines = build_header_lines(build, "metric")
    text = "\n".join(lines)
    assert "B3" in text
    assert "1 pallets" in text
    assert "400.0 mm" in text
    assert "35.0 kg" in text


def test_layer_detail_line_has_kind_and_sku_counts():
    build = _one_layer_build("B1", sku_id="A")
    line = layer_detail_line(build.layers[0])
    assert "Full" in line
    assert "A" in line


def test_over_60_note_matches_spec_verbatim_with_last_build_id():
    builds = [_one_layer_build(f"B{i}") for i in range(1, 62)]
    result = _synthetic_result(builds)
    note = over_60_note(result)
    assert note == "Builds B61\u2013B61 are listed above; download a single build's PDF from the build table"


def test_footer_note_matches_spec_verbatim():
    assert FOOTER_NOTE == (
        "Support and crush limits are checked with an approximate load model "
        "(rigid cases, weight shared by contact area). Centre of gravity and "
        "wrap/strapping are not assessed."
    )


# --- select_builds / build_ids -----------------------------------------


def test_select_builds_none_returns_all_in_result_order():
    builds = [_one_layer_build("B1"), _one_layer_build("B2")]
    result = _synthetic_result(builds)
    assert select_builds(result, None) == builds


def test_select_builds_filters_and_preserves_requested_order():
    b1, b2 = _one_layer_build("B1"), _one_layer_build("B2")
    result = _synthetic_result([b1, b2])
    assert select_builds(result, ["B2", "B1"]) == [b2, b1]


def test_select_builds_unknown_id_raises_with_index():
    from palletopt_api.report_mixed import UnknownBuildIdError

    result = _synthetic_result([_one_layer_build("B1")])
    try:
        select_builds(result, ["B1", "BOGUS"])
        raise AssertionError("expected UnknownBuildIdError")
    except UnknownBuildIdError as exc:
        assert exc.index == 1
        assert exc.build_id == "BOGUS"


# --- endpoint: structure, page counts, filtering, errors ---------------


def test_report_pdf_valid_imperial_is_letter_pdf(client):
    resp = client.post("/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs(), "imperial"))
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == 'attachment; filename="mixed-pallet-report.pdf"'
    body = resp.content
    assert body.startswith(b"%PDF-")
    match = MEDIABOX_RE.search(body)
    assert match is not None
    width, height = float(match.group(1)), float(match.group(2))
    assert (width, height) == (612.0, 792.0)


def test_report_pdf_valid_metric_is_a4_pdf(client):
    resp = client.post("/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs(), "metric"))
    assert resp.status_code == 200
    match = MEDIABOX_RE.search(resp.content)
    assert match is not None
    width, _height = float(match.group(1)), float(match.group(2))
    assert round(width, 2) == 595.28


def test_report_pdf_page_count_one_build(client, monkeypatch):
    """1 SKU (fits on the single SKU-table page) + 1 synthetic build with
    1 layer (fits on one build page, no continuation): summary section
    is 2 pages (SKU table + results), plus 1 build page = 3 content
    pages. `/Type /Page` also matches the document's one `/Type /Pages`
    root, so the raw count is pages + 1 (same convention as
    `test_report_vehicle.py`).
    """
    result = _synthetic_result([_one_layer_build("B1")])
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs(skus=[_sku("A")]), "imperial")
    )
    assert resp.status_code == 200
    assert resp.content.count(b"/Type /Page") == 3 + 1


def test_report_pdf_page_count_61_builds_adds_summary_table(client, monkeypatch):
    """61 one-layer synthetic builds: 60 get a detail page (MAX_BUILD_PAGES),
    build 61 does not; instead one extra 'All builds' summary page is
    appended. Summary section (2) + 60 build pages + 1 summary table = 63
    content pages.
    """
    builds = [_one_layer_build(f"B{i}") for i in range(1, 62)]
    result = _synthetic_result(builds)
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs(skus=[_sku("A")]), "imperial")
    )
    assert resp.status_code == 200
    assert resp.content.count(b"/Type /Page") == 63 + 1


def test_report_pdf_61_builds_without_cap_when_build_ids_given(client, monkeypatch):
    """`build_ids` bypasses the 60-build cap and the >60 summary table:
    exactly the requested builds get detail pages."""
    builds = [_one_layer_build(f"B{i}") for i in range(1, 62)]
    result = _synthetic_result(builds)
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf",
        json=_report_request(_mixed_inputs(skus=[_sku("A")]), "imperial", build_ids=["B61"]),
    )
    assert resp.status_code == 200
    # summary section (2) + exactly 1 requested build page = 3 content pages.
    assert resp.content.count(b"/Type /Page") == 3 + 1


def test_report_pdf_build_ids_filters_to_requested_build(client, monkeypatch):
    b1, b2 = _one_layer_build("B1", sku_id="A"), _one_layer_build("B2", sku_id="B")
    result = _synthetic_result([b1, b2])
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf",
        json=_report_request(_mixed_inputs(skus=[_sku("A"), _sku("B")]), "imperial", build_ids=["B2"]),
    )
    assert resp.status_code == 200
    assert resp.content.count(b"/Type /Page") == 3 + 1  # summary section (2) + 1 requested build page


def test_report_pdf_unknown_build_id_422(client):
    resp = client.post(
        "/api/mixed-pallet/report.pdf",
        json=_report_request(_mixed_inputs(), "imperial", build_ids=["BOGUS"]),
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail[0]["loc"] == ["body", "build_ids", 0]
    assert "BOGUS" in detail[0]["msg"]


def test_report_pdf_all_plans_abandoned_maps_to_422(client, monkeypatch):
    def _boom(inputs, *, executor=None):
        raise MixedLimitError("This order needs more than 2,000 pallets (limit 2,000).")

    monkeypatch.setattr(routes_mixed, "build_mixed_pallets", _boom)
    resp = client.post("/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs()))
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail == [
        {
            "loc": ["body", "skus"],
            "msg": "This order needs more than 2,000 pallets (limit 2,000).",
            "type": "value_error",
        }
    ]


# --- degraded pool (same seam as the solve route / routes_casedesign.py) ---


def _fake_executor():
    class _FakeExecutor:
        def __init__(self):
            self.shutdown_calls = []

        def shutdown(self, *, wait, cancel_futures):
            self.shutdown_calls.append((wait, cancel_futures))

    return _FakeExecutor()


def test_report_pdf_degraded_pool_replaced(client, monkeypatch):
    result = _synthetic_result([_one_layer_build("B1")]).model_copy(
        update={"meta": MixedMeta(timings_ms={"total": 0.0}, pool_degraded=True, plans_tried=[])}
    )
    old_executor = _fake_executor()
    new_executor = _fake_executor()
    client.app.state.case_executor = old_executor
    monkeypatch.setattr(api_main, "_build_case_executor", lambda: new_executor)
    monkeypatch.setattr(routes_mixed, "build_mixed_pallets", lambda inputs, *, executor=None: result)

    resp = client.post("/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs()))
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")
    assert old_executor.shutdown_calls == [(False, True)]
    assert client.app.state.case_executor is new_executor


def test_max_build_pages_is_60():
    assert MAX_BUILD_PAGES == 60
