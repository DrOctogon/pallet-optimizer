"""Tests for `POST /api/mixed-pallet/report.pdf` (design spec §9, §6
report row, P-I6, A-I7; task A2; fix round 1 R22).

Follows `test_report_case.py`'s method: PDF *text* is asserted on the
pure line/field-building functions in `report_mixed.py` (the same
functions `build_mixed_report` draws from), never by parsing a
compressed PDF content stream. Structural PDF checks (status,
content-type, `/MediaBox`, page counts via `/Type /Page` occurrences)
run against the real endpoint, the same way `test_report.py`/
`test_report_vehicle.py` do.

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
    BUILD_LIST_HEADERS,
    FOOTER_NOTE,
    MAX_BUILD_PAGES,
    MIN_HEADER_ROW_GAP,
    SKU_TABLE_HEADERS,
    TooManyBuildIdsError,
    _label_groups,
    build_continued_header_text,
    build_header_lines,
    build_list_row_fields,
    build_list_rows_that_fit,
    build_side_elevation_drawing,
    cog_line,
    layer_band_group_label,
    layer_band_label,
    layer_detail_line,
    layer_top_view_drawing,
    over_60_note,
    pallet_lines,
    select_builds,
    side_elevation_caption,
    sku_row_fields,
    strategy_label,
    summary_line_text,
    summary_lines,
    table_first_row_y,
    table_header_rule_y,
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
from reportlab.graphics.shapes import String
from reportlab.pdfbase import pdfmetrics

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


def _one_layer_build(
    build_id: str,
    sku_id: str = "A",
    *,
    cog_offset_mm: float = 0.0,
    cog_within_limit: bool | None = None,
) -> PalletBuild:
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
        cog_offset_mm=cog_offset_mm,
        cog_within_limit=cog_within_limit,
    )


def _many_layer_build(
    build_id: str,
    n_layers: int,
    sku_id: str = "A",
    *,
    cog_offset_mm: float = 0.0,
    cog_within_limit: bool | None = None,
) -> PalletBuild:
    """A2-C1 repro (R26): a build with many thin layers, the same shape
    as a real 1-SKU/15 mm-tall/qty-1000 solve (the review's 77-layer
    repro) -- synthetic so the test stays fast and doesn't need a real
    solve (R5). `load_height_mm` is pallet height (R13: GMA_PALLET's
    150 mm) plus the layers' own total height, same convention a real
    solve uses (confirmed against `_one_layer_build`'s 150 + 250 = 400).
    """
    layers = [
        MixedLayer(
            index=i,
            kind="full",
            z_mm=i * 15.0,
            height_mm=15.0,
            weight_kg=0.5,
            placements=[
                MixedPlacement(
                    sku_id=sku_id,
                    x_mm=0.0,
                    y_mm=0.0,
                    z_mm=i * 15.0,
                    dx_mm=300.0,
                    dy_mm=200.0,
                    dz_mm=15.0,
                    upright="H",
                    build_order=i + 1,
                )
            ],
        )
        for i in range(n_layers)
    ]
    return PalletBuild(
        build_id=build_id,
        copies=1,
        load_height_mm=GMA_PALLET["height_mm"] + n_layers * 15.0,
        gross_weight_kg=n_layers * 0.5 + 25.0,
        sku_counts=[SkuCount(sku_id=sku_id, cases=n_layers)],
        layers=layers,
        cog_offset_mm=cog_offset_mm,
        cog_within_limit=cog_within_limit,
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
            max_cog_offset_mm=max((b.cog_offset_mm for b in builds), default=0.0),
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


# --- B9 (task A4, spec §2): "Max off-centre" inputs line ---------------


def test_pallet_lines_max_off_centre_none_when_no_limit_set():
    from palletopt_solver.mixed import MixedPalletInputs

    inputs = MixedPalletInputs.model_validate(_mixed_inputs())  # GMA_CONSTRAINTS sets no limit
    lines = pallet_lines(inputs, "metric")
    assert "Max off-centre: none" in lines


def test_pallet_lines_max_off_centre_shows_formatted_value_metric():
    from palletopt_solver.mixed import MixedPalletInputs

    constraints = {**GMA_CONSTRAINTS, "max_cog_offset_mm": 50.0}
    inputs = MixedPalletInputs.model_validate(_mixed_inputs(constraints=constraints))
    lines = pallet_lines(inputs, "metric")
    assert "Max off-centre: 50.0 mm" in lines


def test_pallet_lines_max_off_centre_shows_formatted_value_imperial():
    from palletopt_solver.mixed import MixedPalletInputs

    constraints = {**GMA_CONSTRAINTS, "max_cog_offset_mm": 50.0}
    inputs = MixedPalletInputs.model_validate(_mixed_inputs(constraints=constraints))
    lines = pallet_lines(inputs, "imperial")
    off_centre_line = next(line for line in lines if line.startswith("Max off-centre:"))
    assert off_centre_line == f"Max off-centre: {50.0 / 25.4:.2f} in"
    assert "mm" not in off_centre_line


# --- B9 (task A4, spec §2): per-build load-balance line -----------------


def test_cog_line_plain_sentence_when_no_limit_set():
    build = _one_layer_build("B1", cog_offset_mm=167.9, cog_within_limit=None)
    line = cog_line(build, "metric")
    assert line == "Load centre of gravity: 167.9 mm from the deck centre"
    assert "over limit" not in line
    assert "Single layer" not in line


def test_cog_line_plain_sentence_when_within_limit():
    build = _many_layer_build("B1", 2, cog_offset_mm=49.1, cog_within_limit=True)
    line = cog_line(build, "metric")
    assert line == "Load centre of gravity: 49.1 mm from the deck centre"
    assert "over limit" not in line


def test_cog_line_over_limit_multi_layer_says_over_limit():
    build = _many_layer_build("B1", 2, cog_offset_mm=111.8, cog_within_limit=False)
    line = cog_line(build, "metric")
    assert line == "Load centre of gravity: 111.8 mm from the deck centre \u2014 over limit"


def test_cog_line_over_limit_single_layer_says_cannot_be_rebalanced():
    """B5: `can_add` never checks balance on an empty pallet, so a single-layer
    build can be over the configured limit and still be built -- its own
    sentence, never the plain \"over limit\" wording a multi-layer build gets.
    """
    build = _one_layer_build("B1", cog_offset_mm=85.5, cog_within_limit=False)
    line = cog_line(build, "metric")
    assert line == (
        "Load centre of gravity: 85.5 mm from the deck centre \u2014 "
        "Single layer \u2014 can't be rebalanced by stacking"
    )
    assert "over limit" not in line


def test_build_header_lines_includes_the_cog_line():
    build = _one_layer_build("B1", cog_offset_mm=167.9, cog_within_limit=None)
    lines = build_header_lines(build, "metric")
    assert cog_line(build, "metric") in lines


# --- R22.2: SKU table is a real table (header row + aligned columns) --


def test_sku_table_headers_has_eight_named_columns():
    assert SKU_TABLE_HEADERS == [
        "SKU",
        "Name",
        "L \u00d7 W \u00d7 H",
        "Weight",
        "Qty",
        "Orientation",
        "Max weight on top",
        "Top only",
    ]


def test_sku_row_fields_matches_header_count():
    from palletopt_solver.mixed import MixedSku

    sku = MixedSku.model_validate(_sku("X", qty=4, max_load_on_top_kg=12.0, top_only=True))
    fields = sku_row_fields(sku, "metric")
    assert len(fields) == len(SKU_TABLE_HEADERS)


def test_sku_row_fields_has_id_qty_orientation_and_top_only():
    from palletopt_solver.mixed import MixedSku

    sku = MixedSku.model_validate(
        _sku("X", qty=4, max_load_on_top_kg=12.0, top_only=True, allowed_upright=["H"])
    )
    fields = sku_row_fields(sku, "metric")
    assert fields[0] == "X"
    assert fields[4] == "4"
    assert fields[5] == "This side up"
    assert fields[7] == "Yes"
    assert "No limit" not in fields[6]


def test_sku_row_fields_no_limit_when_max_on_top_is_none():
    from palletopt_solver.mixed import MixedSku

    sku = MixedSku.model_validate(_sku("Y", max_load_on_top_kg=None, top_only=False))
    fields = sku_row_fields(sku, "metric")
    assert fields[6] == "No limit"
    assert fields[7] == "No"


def test_sku_row_fields_any_side_up_when_all_three_uprights_allowed():
    from palletopt_solver.mixed import MixedSku

    sku = MixedSku.model_validate(_sku("Z", allowed_upright=["H", "W", "L"]))
    fields = sku_row_fields(sku, "metric")
    assert fields[5] == "Any side up"


def test_sku_row_fields_custom_orientation_shows_the_letters():
    from palletopt_solver.mixed import MixedSku

    sku = MixedSku.model_validate(_sku("Z", allowed_upright=["H", "W"]))
    fields = sku_row_fields(sku, "metric")
    assert fields[5] == "H/W"


# --- R22.3: plurals matching mixedText.ts's summaryLine wording --------


def test_summary_line_text_singular_pallet_build_and_case():
    result = _synthetic_result([_one_layer_build("B1")])
    text = summary_line_text(result.summary)
    assert "1 pallet (1 build)" in text
    assert "1 case" in text
    assert "1 pallets" not in text
    assert "1 builds" not in text
    assert "1 cases" not in text


def test_summary_line_text_pluralizes_for_multiple():
    result = _synthetic_result([_one_layer_build("B1", sku_id="A"), _one_layer_build("B2", sku_id="B")])
    text = summary_line_text(result.summary)
    assert "2 pallets (2 builds)" in text
    assert "2 cases" in text


def test_summary_line_text_omits_mixed_layers_clause_when_zero():
    result = _synthetic_result([_one_layer_build("B1")])
    assert result.summary.mixed_layers == 0
    assert "mixed layer" not in summary_line_text(result.summary)


def test_summary_line_text_shows_singular_mixed_layer():
    result = _synthetic_result([_one_layer_build("B1")])
    summary = result.summary.model_copy(update={"mixed_layers": 1})
    text = summary_line_text(summary)
    assert "1 mixed layer" in text
    assert "1 mixed layers" not in text


def test_summary_line_text_rounds_volume_percentage_whole():
    result = _synthetic_result([_one_layer_build("B1")])
    summary = result.summary.model_copy(update={"volume_used_frac": 0.7055})
    assert "71% of usable volume" in summary_line_text(summary)


def test_summary_lines_separate_strategy_says_mixing_didnt_help():
    result = _synthetic_result([_one_layer_build("B1")])
    separate = result.model_copy(
        update={"summary": result.summary.model_copy(update={"strategy": "separate"})}
    )
    lines = summary_lines(separate, "metric")
    assert any("didn't save a pallet" in line for line in lines)


# --- R24.1: >= 3 pt of clear space between a table's header rule and ----
# --- the top of its first body row (previously ~0.5 pt, rows touched) ---


def test_table_first_row_leaves_at_least_3pt_below_rule():
    header_y = 500.0
    rule_y = table_header_rule_y(header_y, 7.5)
    first_row_y = table_first_row_y(rule_y, "Helvetica", 7.0)
    ascent, _descent = pdfmetrics.getAscentDescent("Helvetica", 7.0)
    gap = rule_y - (first_row_y + ascent)
    assert gap >= MIN_HEADER_ROW_GAP - 1e-9


def test_table_first_row_is_below_the_rule():
    header_y = 500.0
    rule_y = table_header_rule_y(header_y, 7.5)
    first_row_y = table_first_row_y(rule_y, "Helvetica", 7.0)
    assert first_row_y < rule_y


def test_min_header_row_gap_is_at_least_3pt():
    assert MIN_HEADER_ROW_GAP >= 3.0


# --- R24.2: the duplicated plan sentence is gone -------------------------


def test_summary_lines_full_layers_line_has_no_plan_clause():
    result = _synthetic_result([_one_layer_build("B1")])
    lines = summary_lines(result, "metric")
    full_layers_line = next(line for line in lines if line.startswith("Full layers:"))
    assert "Plan:" not in full_layers_line


def test_summary_lines_mixed_strategy_states_plan_exactly_once():
    result = _synthetic_result([_one_layer_build("B1")])  # strategy="mixed" by default
    lines = summary_lines(result, "metric")
    text = "\n".join(lines)
    assert text.count("Mixed SKUs on shared pallets") == 1
    assert "Plan:" not in text


def test_summary_lines_separate_strategy_states_plan_exactly_once():
    result = _synthetic_result([_one_layer_build("B1")])
    separate = result.model_copy(
        update={"summary": result.summary.model_copy(update={"strategy": "separate"})}
    )
    lines = summary_lines(separate, "metric")
    text = "\n".join(lines)
    assert text.count("Each SKU on its own pallets") == 1
    assert "Plan:" not in text


# --- R22.4: no internal plan id ever reaches the PDF --------------------


def test_strategy_label_mixed():
    assert strategy_label("mixed") == "Mixed SKUs on shared pallets"


def test_strategy_label_separate():
    assert strategy_label("separate") == "Each SKU on its own pallets"


def test_summary_lines_never_shows_internal_plan_id():
    result = _synthetic_result([_one_layer_build("B1")])
    with_plan_id = result.model_copy(
        update={"summary": result.summary.model_copy(update={"plan": "mixed/extreme_point/0.15"})}
    )
    text = "\n".join(summary_lines(with_plan_id, "metric"))
    assert "extreme_point" not in text
    assert "0.15" not in text
    assert "Mixed SKUs on shared pallets" in text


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
    assert "1 pallet" in text
    assert "1 pallets" not in text
    assert "400.0 mm" in text
    assert "35.0 kg" in text


def test_build_header_lines_pluralizes_multiple_copies():
    build = _one_layer_build("B4").model_copy(update={"copies": 3})
    lines = build_header_lines(build, "metric")
    assert "Build B4 \u00d7 3 pallets" in lines[0]


def test_build_continued_header_text_appends_continued():
    assert build_continued_header_text("B1") == "Build B1 (continued)"


def test_layer_detail_line_has_kind_and_sku_counts():
    build = _one_layer_build("B1", sku_id="A")
    line = layer_detail_line(build.layers[0])
    assert "Full" in line
    assert "A" in line


# --- R22.5: build-list table (Layer, Kind, Contents, Height, Weight) ---


def test_build_list_headers_has_five_named_columns():
    assert BUILD_LIST_HEADERS == ["Layer", "Kind", "Contents", "Height", "Weight"]


def test_build_list_row_fields_matches_header_count():
    build = _one_layer_build("B1", sku_id="A")
    fields = build_list_row_fields(build.layers[0], "metric")
    assert len(fields) == len(BUILD_LIST_HEADERS)


def test_build_list_row_fields_has_layer_kind_contents_height_weight():
    build = _one_layer_build("B1", sku_id="A")
    fields = build_list_row_fields(build.layers[0], "metric")
    assert fields[0] == "Layer 1"
    assert fields[1] == "Full"
    assert "A" in fields[2]
    assert fields[3] == "250.0 mm"
    assert fields[4] == "10.0 kg"


# --- R22.6: side-elevation band labels and the relocated load-height note --


def test_layer_band_label_names_layer_and_height():
    build = _one_layer_build("B1")
    assert layer_band_label(build.layers[0], "metric") == "Layer 1 \u00b7 250.0 mm"


def test_side_elevation_caption_carries_the_load_height_sentence():
    build = _one_layer_build("B1")
    assert side_elevation_caption(build, "metric") == "Side elevation \u2014 Load height 400.0 mm"


def test_over_60_note_matches_spec_verbatim_with_last_build_id():
    builds = [_one_layer_build(f"B{i}") for i in range(1, 62)]
    result = _synthetic_result(builds)
    note = over_60_note(result)
    assert note == "Builds B61\u2013B61 are listed above; download a single build's PDF from the build table"


def test_footer_note_matches_spec_verbatim():
    assert FOOTER_NOTE == (
        "Support and crush limits are checked with an approximate load model "
        "(rigid cases, weight shared by contact area). Centre of gravity assumes "
        "uniform density within each case; wrap/strapping are not assessed."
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


# --- R34/API-I1: select_builds dedupes and caps build_ids --------------


def test_select_builds_dedupes_repeated_ids_preserving_first_seen_order():
    b1, b2 = _one_layer_build("B1"), _one_layer_build("B2")
    result = _synthetic_result([b1, b2])
    # "B1" repeated should collapse to a single entry; first-seen order
    # of the *distinct* ids is "B1" then "B2".
    assert select_builds(result, ["B1", "B2", "B1", "B1"]) == [b1, b2]


def test_select_builds_60_distinct_ids_is_not_capped():
    builds = [_one_layer_build(f"B{i}") for i in range(1, 61)]
    result = _synthetic_result(builds)
    assert select_builds(result, [f"B{i}" for i in range(1, 61)]) == builds


def test_select_builds_61_distinct_ids_raises_toomanybuildidserror():
    builds = [_one_layer_build(f"B{i}") for i in range(1, 62)]
    result = _synthetic_result(builds)
    try:
        select_builds(result, [f"B{i}" for i in range(1, 62)])
        raise AssertionError("expected TooManyBuildIdsError")
    except TooManyBuildIdsError as exc:
        assert exc.distinct_count == 61


def test_select_builds_5000_repeats_of_one_id_is_fast_and_dedupes():
    """The API-I1 repro: a request body can repeat one *valid* id any
    number of times. De-duping first means this costs one lookup, not
    5,000, and never gets near the MAX_BUILD_PAGES cap (measured
    in-process per the review's own methodology, no server)."""
    import time

    builds = [_one_layer_build("B1")]
    result = _synthetic_result(builds)
    start = time.monotonic()
    selected = select_builds(result, ["B1"] * 5000)
    elapsed = time.monotonic() - start
    assert selected == builds
    assert elapsed < 2.0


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
    """R22.1: 1 SKU (fits on the single SKU-table page) + 1 synthetic
    build with 1 layer (fits on one build page, no continuation): the
    summary section (inputs + SKU table + results + unplaceable) is now
    a single page -- not a near-empty 2-page split -- plus 1 build page
    = 2 content pages. `/Type /Page` also matches the document's one
    `/Type /Pages` root, so the raw count is pages + 1 (same convention
    as `test_report_vehicle.py`).
    """
    result = _synthetic_result([_one_layer_build("B1")])
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs(skus=[_sku("A")]), "imperial")
    )
    assert resp.status_code == 200
    assert resp.content.count(b"/Type /Page") == 2 + 1


def test_report_pdf_page_count_61_builds_adds_summary_table(client, monkeypatch):
    """61 one-layer synthetic builds: 60 get a detail page (MAX_BUILD_PAGES),
    build 61 does not; instead one extra 'All builds' summary page is
    appended. Summary section (now 1 page, R22.1) + 60 build pages + 1
    summary table = 62 content pages.
    """
    builds = [_one_layer_build(f"B{i}") for i in range(1, 62)]
    result = _synthetic_result(builds)
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs(skus=[_sku("A")]), "imperial")
    )
    assert resp.status_code == 200
    assert resp.content.count(b"/Type /Page") == 62 + 1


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
    # summary section (1, R22.1) + exactly 1 requested build page = 2 content pages.
    assert resp.content.count(b"/Type /Page") == 2 + 1


def test_report_pdf_build_ids_filters_to_requested_build(client, monkeypatch):
    b1, b2 = _one_layer_build("B1", sku_id="A"), _one_layer_build("B2", sku_id="B")
    result = _synthetic_result([b1, b2])
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf",
        json=_report_request(_mixed_inputs(skus=[_sku("A"), _sku("B")]), "imperial", build_ids=["B2"]),
    )
    assert resp.status_code == 200
    assert resp.content.count(b"/Type /Page") == 2 + 1  # summary section (1, R22.1) + 1 requested build page


def test_report_pdf_unknown_build_id_422(client):
    resp = client.post(
        "/api/mixed-pallet/report.pdf",
        json=_report_request(_mixed_inputs(), "imperial", build_ids=["BOGUS"]),
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail[0]["loc"] == ["body", "build_ids", 0]
    assert "BOGUS" in detail[0]["msg"]


def test_report_pdf_build_ids_dedupes_repeated_valid_id(client, monkeypatch):
    """A repeated valid id (R34/API-I1) renders that one build once, not
    once per repeat."""
    result = _synthetic_result([_one_layer_build("B1")])
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf",
        json=_report_request(_mixed_inputs(skus=[_sku("A")]), "imperial", build_ids=["B1", "B1", "B1"]),
    )
    assert resp.status_code == 200
    # summary section (1, R22.1) + exactly 1 build page (B1 once, not 3 times).
    assert resp.content.count(b"/Type /Page") == 2 + 1


def test_report_pdf_too_many_distinct_build_ids_422(client, monkeypatch):
    builds = [_one_layer_build(f"B{i}") for i in range(1, 62)]
    result = _synthetic_result(builds)
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf",
        json=_report_request(
            _mixed_inputs(skus=[_sku("A")]), "imperial", build_ids=[f"B{i}" for i in range(1, 62)]
        ),
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail == [
        {
            "loc": ["body", "build_ids"],
            "msg": "Choose at most 60 builds for one PDF.",
            "type": "value_error",
        }
    ]


def test_report_pdf_build_ids_over_2000_raw_entries_422_before_any_work(client, monkeypatch):
    """A raw `build_ids` list longer than 2,000 entries is rejected by
    request validation before `run_mixed` (any solve/draw work) ever
    runs (R34/API-I1) -- even if every entry is the same repeated id."""

    def _boom(app, inputs):
        raise AssertionError("run_mixed must not be called for an over-cap raw build_ids list")

    monkeypatch.setattr(routes_mixed, "run_mixed", _boom)
    resp = client.post(
        "/api/mixed-pallet/report.pdf",
        json=_report_request(_mixed_inputs(), "imperial", build_ids=["B1"] * 2001),
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail[0]["loc"] == ["body", "build_ids"]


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


# --- R26 (A2-C1): build-list table paginates; many-layer builds never ---
# --- lose their top views / side elevation off-page ---------------------


def test_build_list_rows_that_fit_caps_to_available_space():
    # 500 -> 460 at 10 pt/row fits 5 rows (500, 490, 480, 470, 460 -- the
    # last one lands exactly on min_y, which is still at/above the line).
    assert build_list_rows_that_fit(100, first_row_y=500.0, min_y=460.0, row_h=10.0) == 5


def test_build_list_rows_that_fit_never_exceeds_rows_count():
    assert build_list_rows_that_fit(2, first_row_y=500.0, min_y=0.0, row_h=10.0) == 2


def test_build_list_rows_that_fit_zero_when_no_room_at_all():
    assert build_list_rows_that_fit(5, first_row_y=100.0, min_y=200.0, row_h=10.0) == 0


def test_build_list_rows_that_fit_pagination_drains_all_77_rows_above_the_footer():
    """A2-C1: simulates the real pagination loop against representative
    A4 geometry (margin + _FOOTER_RESERVE = 60.0) and proves the
    invariant the review asked for directly on the pure function that
    drives it: every one of 77 rows gets drawn, split across more than
    one page, and the last row drawn on each page never crosses the
    footer line -- the exact bug (a page's rows running straight
    through and past the footer, forever) A2-C1 reported.
    """
    min_y = 60.0
    row_h = 10.0
    first_row_y_page1 = 650.0  # after the build header + "Build list" caption
    first_row_y_cont = 700.0  # a "(continued)" page has no build-header body lines
    remaining = 77
    pages = 0
    seen = 0
    first = True
    while remaining > 0:
        first_row_y = first_row_y_page1 if first else first_row_y_cont
        n = build_list_rows_that_fit(remaining, first_row_y, min_y, row_h)
        assert n > 0, "a fresh page must fit at least one build-list row"
        last_row_y = first_row_y - (n - 1) * row_h
        assert last_row_y >= min_y  # the drawn rows never cross the footer
        if n < remaining:
            assert first_row_y - n * row_h < min_y  # one more row really wouldn't fit
        remaining -= n
        seen += n
        pages += 1
        first = False
    assert seen == 77
    assert pages > 1  # 77 rows really did need more than one page


def test_report_pdf_77_layer_build_paginates_without_pathological_page_count(client, monkeypatch):
    """A2-C1 repro: before the fix, a build whose table alone overflows
    a page redrew the same full, still-overflowing table once per
    layer (the first layer's `new_page()` never actually freed any
    room), producing a dozens-of-pages document with no visible top
    views or side elevation for that build (81 pages for a comparable
    77-layer, 1-SKU order per the review). After the fix the table
    itself paginates, so the build's page count stays bounded and the
    document ends normally.
    """
    build = _many_layer_build("B1", 77)
    result = _synthetic_result([build])
    _patch_run_mixed(monkeypatch, result)
    resp = client.post(
        "/api/mixed-pallet/report.pdf", json=_report_request(_mixed_inputs(skus=[_sku("A")]), "metric")
    )
    assert resp.status_code == 200
    assert resp.content.startswith(b"%PDF-")
    page_count = resp.content.count(b"/Type /Page") - 1  # minus the one /Type /Pages root
    assert 1 < page_count < 15


def test_report_pdf_real_pipeline_build_list_table_drawn_once(monkeypatch):
    """R30 (A2-F3-C1): the real solver, not a synthetic 1-case-per-layer
    fixture. Runs the exact pipeline `routes_mixed.py`'s report endpoint
    calls (`build_mixed_pallets` then `build_mixed_report`, in-process,
    no server/TestClient -- the review's own repro method) on the task
    brief's R26 input: 1 SKU 300x200x15 mm, 0.5 kg, qty 1,000, GMA
    pallet, default constraints. The real solver packs many cases per
    layer (never hard-coded here -- every assertion below uses whatever
    `build_mixed_pallets` actually returns), landing the build-list
    table's row count well under its own single-page ceiling. Before
    the fix, `redraw_table_on_grid_pages = table_pages == 1` redrew that
    *entire* table on all of the (many) top-view-grid continuation
    pages, producing a 19-page document for this exact input; after the
    fix the table is drawn exactly once per build.
    """
    import palletopt_api.report_mixed as report_mixed
    from palletopt_api.report_mixed import MixedReportRequest, build_mixed_report, layer_caption
    from palletopt_solver.mixed import MixedPalletInputs, build_mixed_pallets

    sku = _sku("A", length_mm=300.0, width_mm=200.0, height_mm=15.0, weight_kg=0.5, qty=1000)
    inputs = MixedPalletInputs.model_validate(_mixed_inputs(skus=[sku]))
    result = build_mixed_pallets(inputs, executor=None)
    assert len(result.builds) == 1
    build = result.builds[0]
    n_layers = len(build.layers)
    assert n_layers > 1  # a real multi-layer build, not a degenerate case

    rows_drawn_per_call: list[int] = []
    real_draw_build_list_table = report_mixed._draw_build_list_table

    def spy(c, rows, col_widths, margin, y, min_y):
        # A2-F4-I1: record the function's own return value (the count of
        # rows it actually drew), never `len(rows)` of its input -- once
        # the table itself needs more than one page, `rows` is the
        # shrinking `remaining` list (input minus what a prior call in
        # the same build already drew), a different, larger quantity
        # than "rows drawn in this call". The two only coincide when the
        # table fits a single page, which this 50-layer fixture always
        # does, so this fix doesn't change this test's own assertion --
        # see the dedicated 100-layer test below for the case where it
        # would have mattered.
        y_after, drawn = real_draw_build_list_table(c, rows, col_widths, margin, y, min_y)
        rows_drawn_per_call.append(drawn)
        return y_after, drawn

    monkeypatch.setattr(report_mixed, "_draw_build_list_table", spy)

    req = MixedReportRequest(inputs=inputs, unit_system="metric")
    pdf_bytes = build_mixed_report(req, result)

    # The table's rows are drawn exactly once in total, across however
    # many pages the table itself needs for its own pagination -- never
    # redrawn again on a later top-view-grid continuation page.
    assert sum(rows_drawn_per_call) == n_layers

    page_count = pdf_bytes.count(b"/Type /Page") - 1  # minus the /Pages root
    assert page_count <= 8

    # Every layer's top view is drawn unconditionally from the same
    # `build.layers` the build-list rows come from (R30: "every layer's
    # top view appears"), asserted on the pure caption builder -- this
    # module's own established method, never by parsing a compressed
    # PDF content stream.
    captions = {layer_caption(layer) for layer in build.layers}
    assert len(captions) == n_layers


def test_report_pdf_real_pipeline_build_list_table_drawn_once_above_the_table_self_pagination_threshold(
    monkeypatch,
):
    """A2-F4-I1: the committed test above (`_drawn_once`, 50 layers)
    never exercises the case where the build-list table itself needs
    more than one page -- for its fixture, `_draw_build_list_table` is
    called exactly once, so `len(rows)` of its input and `drawn` (its
    own return value) happen to be equal and the committed spy's flaw
    (measuring input length, not rows actually drawn) stays hidden. This
    test uses a real-pipeline instance at the ~100-layer scale the task
    asked the reviewer to construct (1 SKU 300x200x13.7 mm, 0.2 kg, qty
    4,000, GMA pallet, default constraints), where the table itself
    paginates (two `_draw_build_list_table` calls per the review's own
    repro: 66 + 34 rows) -- the spy here asserts on `drawn`, the only
    quantity that is actually "rows drawn", and is never hard-coded to
    this instance's own 100/66/34 since every number below is read off
    whatever the real solver and table layout actually produce.
    """
    import palletopt_api.report_mixed as report_mixed
    from palletopt_api.report_mixed import MixedReportRequest, build_mixed_report
    from palletopt_solver.mixed import MixedPalletInputs, build_mixed_pallets

    sku = _sku("A", length_mm=300.0, width_mm=200.0, height_mm=13.7, weight_kg=0.2, qty=4000)
    inputs = MixedPalletInputs.model_validate(_mixed_inputs(skus=[sku]))
    result = build_mixed_pallets(inputs, executor=None)
    assert len(result.builds) == 1
    build = result.builds[0]
    n_layers = len(build.layers)
    assert n_layers > 50  # really at the self-pagination scale, not the 50-layer fixture's own scale

    drawn_counts: list[int] = []
    real_draw_build_list_table = report_mixed._draw_build_list_table

    def spy(c, rows, col_widths, margin, y, min_y):
        y_after, drawn = real_draw_build_list_table(c, rows, col_widths, margin, y, min_y)
        drawn_counts.append(drawn)
        return y_after, drawn

    monkeypatch.setattr(report_mixed, "_draw_build_list_table", spy)

    req = MixedReportRequest(inputs=inputs, unit_system="metric")
    pdf_bytes = build_mixed_report(req, result)

    # The table itself needed more than one call to draw all its rows
    # (the scale this test exists to exercise) -- otherwise this test
    # would be no different from the 50-layer one above.
    assert len(drawn_counts) > 1
    assert sum(drawn_counts) == n_layers

    page_count = pdf_bytes.count(b"/Type /Page") - 1  # minus the /Pages root
    assert page_count <= 12  # 9 observed by the reviewer; headroom without being vacuous


def test_report_pdf_77_layer_build_all_layer_captions_present(client, monkeypatch):
    """Every one of the 77 layers' build-list row is actually built
    (never dropped by the pagination loop) -- `build_list_row_fields`
    is the single source `_draw_build_list_table` draws from, so if
    every layer produces a distinct, present row here, the real
    drawing loop (which iterates the same `build.layers` unconditionally)
    cannot have skipped any of them either.
    """
    build = _many_layer_build("B1", 77)
    rows = [build_list_row_fields(layer, "metric") for layer in build.layers]
    assert [r[0] for r in rows] == [f"Layer {i}" for i in range(1, 78)]
    assert len({r[0] for r in rows}) == 77


# --- R26 (A2-C1): thin side-elevation bands get a grouped label ---------


def test_layer_band_group_label_single_layer_matches_layer_band_label():
    build = _one_layer_build("B1")
    layers = build.layers
    assert layer_band_group_label(layers, 0, 0, "metric") == layer_band_label(layers[0], "metric")


def test_layer_band_group_label_ranges_sum_the_heights():
    build = _many_layer_build("B1", 5)
    layers = build.layers
    label = layer_band_group_label(layers, 0, 4, "metric")
    assert label == "Layers 1\u20135 \u00b7 75.0 mm"


def test_label_groups_merges_a_too_short_trailing_remainder():
    """A2-C1 repro: 7 bands of 4.0 pt, min_h=10.0 pt groups 3-at-a-time
    (12.0 pt) leaving a trailing remainder of 1 band (4.0 pt) -- short
    of the 10.0 pt threshold and too close to the group before it. The
    remainder must be merged into the previous group, not left on its
    own (every group's height is >= min_h, except when there's only
    one group in total).
    """
    heights = [4.0] * 7
    groups = _label_groups(heights, min_h=10.0)
    assert sum(end - start + 1 for start, end in groups) == 7  # every band accounted for exactly once
    assert groups[-1] == (3, 6)  # the trailing 1-band remainder (6) merged into the prior group (3-5)
    for start, end in groups[:-1]:
        assert sum(heights[start : end + 1]) >= 10.0


def test_label_groups_single_group_when_everything_is_under_threshold():
    heights = [1.0, 1.0, 1.0]
    assert _label_groups(heights, min_h=100.0) == [(0, 2)]


def test_build_side_elevation_drawing_group_labels_never_overlap_vertically():
    """A2-C1 repro: renders the real drawing function for a 77-layer
    build in a small box (forcing thin bands) and asserts every pair of
    consecutive group-label y-positions is separated by at least one
    font's worth of room -- the exact defect found in the round-4
    render (a too-short trailing group's label sitting on top of its
    neighbour's).
    """
    build = _many_layer_build("B1", 77)
    drawing = build_side_elevation_drawing(build, 1219.2, 150.0, "metric", 416.0, 154.0)
    labels = sorted(s.y for s in _strings(drawing))
    assert len(labels) >= 2
    for prev_y, next_y in zip(labels, labels[1:], strict=False):
        assert next_y - prev_y >= 5.0  # Helvetica 6 pt needs about this much to not collide


# --- R26 (A2-I1): the pallet name is sanitized like every other string --


def test_pallet_lines_sanitizes_control_characters_in_pallet_name():
    from palletopt_solver.mixed import MixedPalletInputs

    dirty_name = "Custom\x07Pallet\x1b[31mRED\x1b[0m\x00end"
    inputs_dict = _mixed_inputs()
    inputs_dict["pallet"] = {**GMA_PALLET, "name": dirty_name}
    inputs = MixedPalletInputs.model_validate(inputs_dict)
    lines = pallet_lines(inputs, "metric")
    text = "\n".join(lines)
    assert "\x07" not in text
    assert "\x1b" not in text
    assert "\x00" not in text


# --- R26 (A2-I2): top-view SKU labels are sanitized and ellipsised ------


def _strings(drawing):
    return [shape for shape in drawing.contents if isinstance(shape, String)]


def test_layer_top_view_drawing_label_is_sanitized():
    layer = MixedLayer(
        index=0,
        kind="full",
        z_mm=0.0,
        height_mm=250.0,
        weight_kg=10.0,
        placements=[
            MixedPlacement(
                sku_id="A",
                x_mm=0.0,
                y_mm=0.0,
                z_mm=0.0,
                dx_mm=400.0,
                dy_mm=300.0,
                dz_mm=250.0,
                upright="H",
                build_order=1,
            )
        ],
    )
    drawing = layer_top_view_drawing(layer, 1219.2, 1016.0, 90.0, 90.0)
    labels = [s.text for s in _strings(drawing)]
    assert labels == ["A"]


def test_layer_top_view_drawing_label_is_ellipsised_to_the_case_width():
    """A 40-char sku_id (the pattern's own max length) in a small,
    densely packed layer must not overflow past its own case rect
    (A2-I2) -- it gets ellipsised like any table cell.
    """
    long_id = "A" * 40
    layer = MixedLayer(
        index=0,
        kind="full",
        z_mm=0.0,
        height_mm=250.0,
        weight_kg=10.0,
        placements=[
            MixedPlacement(
                sku_id=long_id,
                x_mm=0.0,
                y_mm=0.0,
                z_mm=0.0,
                dx_mm=40.0,
                dy_mm=40.0,
                dz_mm=250.0,
                upright="H",
                build_order=1,
            )
        ],
    )
    drawing = layer_top_view_drawing(layer, 40.0, 40.0, 90.0, 90.0)
    labels = [s.text for s in _strings(drawing)]
    assert len(labels) == 1
    assert labels[0] != long_id
    assert labels[0].endswith("\u2026")
    assert long_id.startswith(labels[0][:-1])


# --- R26: a "stack/..." plan id is just as "mixed" as "mixed/..." ------


def test_strategy_label_stack_plan_id_is_mixed_sentence():
    assert strategy_label("stack/extreme_point") == "Mixed SKUs on shared pallets"
    assert strategy_label("stack/max_rects") == "Mixed SKUs on shared pallets"
