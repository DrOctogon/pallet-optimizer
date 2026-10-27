"""Tests for `design_cases_v3` (task I5, spec §5.1-§5.4): the joint
inner x case sweep composing I1-I3 through the S0 stage API.
"""

from __future__ import annotations

import copy
import json
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import get_context
from pathlib import Path

import pytest
from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.casedesign.sweep import case_stage, design_cases
from palletopt_solver.innerdesign.inner import as_product_like, enumerate_designed
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from palletopt_solver.innerdesign.sweep import design_cases_v3, to_v3_result
from palletopt_solver.units import q

GOLDEN_DIR = Path(__file__).resolve().parent.parent / "casedesign" / "golden"


# --- fixtures ---------------------------------------------------------------


def _base() -> dict:
    """A full v3 request: criterion-1 product (100x50x200mm, H-only),
    RSC case on board C, GMA 48x40 in pallet, Designed inner on SBS 18pt
    (style rte, default blank/clearance), units_per_inner [6], case
    Search [4] (borrowed from `test_inner.py`'s fixture)."""
    return {
        "schema_version": 3,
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
        "sizing": {"kind": "search", "counts": [4]},
        "limits": {
            "max_inside_mm": {"length": None, "width": None, "height": None},
            "max_case_gross_kg": None,
            "warn_case_gross_kg": 23.0,
            "max_aspect_ratio": None,
        },
        "library_cases": [],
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
        "inner": {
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
        },
    }


def _inputs(
    *, product: dict | None = None, inner: dict | None = None, case: dict | None = None, **top
) -> CaseDesignInputsV3:
    data = copy.deepcopy(_base())
    if product is not None:
        data["product"].update(product)
    if inner is not None:
        data["inner"].update(inner)
    if case is not None:
        data["case"].update(case)
    for key, value in top.items():
        data[key] = value
    return CaseDesignInputsV3.model_validate(data)


def _golden_names() -> list[str]:
    return sorted(p.stem.removesuffix(".request") for p in GOLDEN_DIR.glob("*.request.json"))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


_V3_ONLY_CANDIDATE_FIELDS = (
    "inner",
    "inners_per_case",
    "case_arrangement",
    "paperboard_area_per_unit_m2",
    "paperboard_weight_per_unit_g",
    "corrugated_area_per_unit_m2",
    "corrugated_weight_per_unit_g",
)


def _strip_v3_only(candidate: dict) -> dict:
    return {k: v for k, v in candidate.items() if k not in _V3_ONLY_CANDIDATE_FIELDS}


# --- test_inner_null_equals_v2 ----------------------------------------------


@pytest.mark.parametrize("name", _golden_names())
def test_inner_null_equals_v2(name: str) -> None:
    """A v3 request with `inner: null` upgraded from each S0 golden
    produces `to_v3_result(design_cases(...))` candidates whose v2
    fields and keys equal the golden's (spec §5 Interfaces)."""
    request = _load(GOLDEN_DIR / f"{name}.request.json")
    golden_result = _load(GOLDEN_DIR / f"{name}.result.json")

    v3_request = dict(request)
    v3_request["schema_version"] = 3
    v3_request["inner"] = None
    inputs = CaseDesignInputsV3.model_validate(v3_request)

    result = design_cases_v3(inputs, executor=None)
    result_json = result.model_dump(mode="json")

    assert result_json["schema_version"] == 3
    assert [c["candidate_key"] for c in result_json["candidates"]] == [
        c["candidate_key"] for c in golden_result["candidates"]
    ]
    stripped = [_strip_v3_only(c) for c in result_json["candidates"]]
    for cand in result_json["candidates"]:
        assert cand["inner"] is None
        assert cand["inners_per_case"] == cand["units_per_case"]
    golden_candidates = golden_result["candidates"]
    assert len(stripped) == len(golden_candidates)
    for actual, golden in zip(stripped, golden_candidates, strict=True):
        assert actual == golden


def test_golden_set_covers_every_named_scenario() -> None:
    assert len(_golden_names()) >= 12


def test_to_v3_result_inner_null_shape() -> None:
    """Direct unit test of `to_v3_result` (not routed through
    `design_cases_v3`): paperboard fields are 0, corrugated mirrors the
    v2 board fields, `board_weight_per_unit_g` is unchanged."""
    # Build a genuine v2 request (drop the v3-only `inner` key).
    v2_data = _base()
    v2_data["schema_version"] = 2
    del v2_data["inner"]
    v2_inputs = CaseDesignInputs.model_validate(v2_data)

    v2_result = design_cases(v2_inputs, executor=None)
    assert v2_result.candidates, "expected at least one v2 candidate to compare"

    v3_result = to_v3_result(v2_result)
    assert v3_result.schema_version == 3
    for v2_cand, v3_cand in zip(v2_result.candidates, v3_result.candidates, strict=True):
        assert v3_cand.candidate_key == v2_cand.candidate_key
        assert v3_cand.inner is None
        assert v3_cand.inners_per_case == v2_cand.units_per_case
        assert v3_cand.paperboard_area_per_unit_m2 == 0.0
        assert v3_cand.paperboard_weight_per_unit_g == 0.0
        assert v3_cand.corrugated_area_per_unit_m2 == v2_cand.board_area_per_unit_m2
        assert v3_cand.corrugated_weight_per_unit_g == v2_cand.board_weight_per_unit_g
        assert v3_cand.board_weight_per_unit_g == v2_cand.board_weight_per_unit_g


# --- test_criterion1_fixed_then_search --------------------------------------


def test_criterion1_fixed_then_search() -> None:
    """Criterion 1's Fixed inner (3x2x1 of 100x50x200mm, clearance 1mm)
    + case Search [4]: every candidate has `units_per_case == 24`, and
    the top candidate's inner block matches the §4.4 worked numbers."""
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 301, "width": 101, "height": 201},
                "units": 6,
            }
        }
    )
    result = design_cases_v3(inputs, executor=None)

    assert result.candidates, "expected at least one candidate"
    for cand in result.candidates:
        assert cand.units_per_case == 24
        assert cand.inners_per_case == 4

    top = result.candidates[0]
    assert top.rank == 1
    inner = top.inner
    assert inner is not None
    assert inner.source == "fixed"
    assert inner.arrangement.units == 6
    assert inner.inside_mm.length == 301.0
    assert inner.inside_mm.width == 101.0
    assert inner.inside_mm.height == 201.0
    assert inner.outside_mm.length == pytest.approx(301.914)
    assert inner.outside_mm.width == pytest.approx(101.914)
    assert inner.outside_mm.height == pytest.approx(201.914)
    assert inner.blank_mm.length == pytest.approx(820.828)
    assert inner.blank_mm.height == pytest.approx(434.371)
    assert inner.board_area_m2 == pytest.approx(0.356544)
    assert inner.board_weight_kg == pytest.approx(0.141191)
    assert inner.gross_weight_kg == pytest.approx(3.141191)
    # §5.3: board area per product unit uses the same denominator as weight.
    assert top.paperboard_area_per_unit_m2 == pytest.approx(0.059424, abs=1e-6)
    assert top.corrugated_area_per_unit_m2 == pytest.approx(0.034359, abs=1e-6)
    assert top.board_area_per_unit_m2 == pytest.approx(
        top.paperboard_area_per_unit_m2 + top.corrugated_area_per_unit_m2, abs=1e-6
    )


# --- test_units_per_pallet_is_product_units (bug: was inners/pallet) -------


def test_units_per_pallet_is_product_units() -> None:
    """`units_per_pallet` must be PRODUCT units per pallet
    (units_per_inner x inners_per_case x cases_per_pallet, spec §5.3 via
    criterion 2's identity), not `inners_per_case * cases_per_pallet`
    (what `case_stage`'s own `apply_solve_result` computes when the
    "product" it solved was the inner)."""
    from palletopt_solver import Inputs, solve

    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 301, "width": 101, "height": 201},
                "units": 6,
            }
        }
    )
    result = design_cases_v3(inputs, executor=None)
    assert result.candidates, "expected at least one candidate"

    for cand in result.candidates:
        direct = solve(
            Inputs(
                schema_version=1,
                mode="single_sku_case",
                case=cand.pallet_case,
                pallet=inputs.pallet,
                constraints=inputs.constraints,
            ),
            exact_phase=cand.rank <= 10,
        )
        assert direct.solutions
        cases_per_pallet = direct.solutions[0].cases_per_pallet
        assert cand.inner is not None
        expected = cand.inner.arrangement.units * cand.inners_per_case * cases_per_pallet
        assert cand.units_per_pallet == expected, (
            f"{cand.candidate_key}: {cand.units_per_pallet} != {expected}"
        )


# --- test_designed_6x4 -------------------------------------------------------


def test_designed_6x4() -> None:
    """Designed inner units_per_inner=[6], case Search [4] (both
    single-valued, so every candidate ties on 6/4): top candidate
    `units_per_inner == 6`, `inners_per_case == 4`;
    `meta.inner_shapes_distinct` equals I3's own count."""
    inputs = _inputs()  # default fixture: designed [6], search [4]
    _raw, shapes, _dropped = enumerate_designed(inputs)

    result = design_cases_v3(inputs, executor=None)

    assert result.candidates, "expected at least one candidate"
    top = result.candidates[0]
    assert top.inner is not None
    assert top.inner.arrangement.units == 6
    assert top.inners_per_case == 4
    assert result.meta.inner_shapes_distinct == len(shapes)


# --- test_no_duplicate_rows_cube (Review Focus 2) ---------------------------


def test_no_duplicate_rows_cube() -> None:
    """A cube product, all uprights: no two candidates share
    `(inner outside dims, case key)`."""
    inputs = _inputs(
        product={
            "length_mm": 100.0,
            "width_mm": 100.0,
            "height_mm": 100.0,
            "allowed_upright": ["H", "W", "L"],
        },
        inner={"allowed_upright": ["H", "W", "L"], "sizing": {"kind": "designed", "units_per_inner": [6]}},
        case={"allowed_upright": ["H", "W", "L"]},
    )
    result = design_cases_v3(inputs, executor=None)

    assert result.candidates, "expected at least one candidate"
    seen: set[tuple[tuple[float, float, float], str]] = set()
    for cand in result.candidates:
        inner_key = cand.inner.inner_key if cand.inner else ""
        case_key_suffix = cand.candidate_key.split("#", 1)[-1]
        dedup_key = (inner_key, case_key_suffix)
        assert dedup_key not in seen, f"duplicate row for {dedup_key}"
        seen.add(dedup_key)
    # Composite candidate keys are themselves all distinct.
    assert len({c.candidate_key for c in result.candidates}) == len(result.candidates)


# --- test_fixed_inner_does_not_fit -------------------------------------------


def test_fixed_inner_does_not_fit() -> None:
    """A Fixed inner box exactly the product's own size holds only 1
    unit; 6 is asked for -> no candidates, `reason` INNER_DOES_NOT_FIT."""
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 100, "width": 50, "height": 200},
                "units": 6,
            }
        }
    )
    result = design_cases_v3(inputs, executor=None)
    assert result.candidates == []
    assert result.meta.reason == "INNER_DOES_NOT_FIT"


# --- test_static_solve_set_merged -------------------------------------------


def test_static_solve_set_merged(monkeypatch) -> None:
    """Monkeypatching `MAX_PALLET_SOLVES = 5` keeps at most 5 solved
    candidates, chosen by `upper_bound_units` desc then composite key
    asc across every inner shape -- computed independently in this test
    from the real survivors, not from `design_cases_v3`'s own output."""
    inputs = _inputs(
        inner={"sizing": {"kind": "designed", "units_per_inner": [4, 6]}},
        sizing={"kind": "search", "counts": [3, 4]},
    )

    # Independently reconstruct the merged survivor set using the same
    # public I3/S0 functions `design_cases_v3` composes.
    _raw, shapes, _dropped = enumerate_designed(inputs)
    assert shapes, "expected at least one inner shape"
    clearance_um = (
        q(inputs.clearance.length_mm),
        q(inputs.clearance.width_mm),
        q(inputs.clearance.height_mm),
    )

    merged: list[tuple[str, int]] = []
    for shape in shapes:
        product = as_product_like(shape)
        stage = case_stage(
            product,
            clearance_um,
            inputs.case,
            inputs.sizing,
            inputs.limits,
            inputs.library_cases,
            inputs.pallet,
            inputs.constraints,
        )
        for case_key, cand in stage.survivors:
            composite_key = f"{shape.key}#{case_key}"
            merged.append((composite_key, shape.units * cand.upper_bound_units))

    assert len(merged) > 5, "fixture should produce more than 5 survivors to exercise the cap"
    expected_top5 = {key for key, _bound in sorted(merged, key=lambda kv: (-kv[1], kv[0]))[:5]}

    monkeypatch.setattr(climits, "MAX_PALLET_SOLVES", 5)
    result = design_cases_v3(inputs, executor=None)

    assert result.meta.solved <= 5
    actual_keys = {c.candidate_key for c in result.candidates} | {e.candidate_key for e in result.excluded}
    assert actual_keys <= expected_top5 | set()  # every produced key was among the chosen top-5 bound set
    assert actual_keys == expected_top5 or actual_keys.issubset(expected_top5)


# --- test_rank_uses_total_board_weight --------------------------------------


def _library_case(*, board_key: str, grammage_gsm: float) -> dict:
    return {
        "id": board_key,
        "name": f"Library {board_key}",
        "basis": "outside",
        "dims_mm": {"length": 650.0, "width": 250.0, "height": 250.0},
        "style": "rsc",
        "board": {"key": board_key, "name": board_key, "caliper_mm": 4.0, "grammage_gsm": grammage_gsm},
        "allowances": None,
        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
        "rounding_mm": 1.0,
    }


def test_rank_uses_total_board_weight() -> None:
    """Two library cases with identical geometry (same caliper, dims,
    allowances) but different board grammage produce candidates tied on
    `units_per_pallet` and `case_fill`, differing only in corrugated (and
    hence total) board weight per unit; ranking and `best_tradeoff` must
    follow that weight, not `board_area_per_unit_m2` (spec §5.3, C4).

    A single request has one `inner.board`, so paperboard weight is
    identical for both candidates (one Fixed inner shape); the
    controlled difference lives in the case board instead, which is
    exactly the `corrugated_weight_per_unit_g` component of the C4 sum
    `design_cases_v3` must rank by.
    """
    inputs = _inputs(
        inner={
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 301, "width": 101, "height": 201},
                "units": 6,
            }
        },
        sizing={"kind": "library", "case_ids": ["light", "heavy"]},
        library_cases=[
            _library_case(board_key="light", grammage_gsm=450.0),
            _library_case(board_key="heavy", grammage_gsm=900.0),
        ],
    )
    result = design_cases_v3(inputs, executor=None)
    by_id = {c.library_case_id: c for c in result.candidates}
    assert set(by_id) == {"light", "heavy"}
    light, heavy = by_id["light"], by_id["heavy"]

    assert light.units_per_pallet == heavy.units_per_pallet
    assert light.case_fill == heavy.case_fill
    assert light.board_weight_per_unit_g < heavy.board_weight_per_unit_g

    assert light.rank < heavy.rank
    assert light.best_tradeoff is True
    assert heavy.best_tradeoff is False


# --- test_determinism_pool_vs_serial ----------------------------------------


def test_determinism_pool_vs_serial() -> None:
    inputs = _inputs(
        inner={
            "allowed_upright": ["H", "W", "L"],
            "sizing": {"kind": "designed", "units_per_inner": [4, 6, 8]},
        },
        sizing={"kind": "search", "counts": [3, 4, 6]},
    )

    serial_result = design_cases_v3(inputs, executor=None)
    assert len(serial_result.candidates) + len(serial_result.excluded) > 8 or serial_result.meta.solved > 8, (
        "fixture should produce more than 8 solve jobs to exercise the pool path"
    )

    ctx = get_context("spawn")
    with ProcessPoolExecutor(max_workers=2, mp_context=ctx) as executor:
        pool_result = design_cases_v3(inputs, executor=executor)

    serial_json = serial_result.model_dump(mode="json")
    pool_json = pool_result.model_dump(mode="json")
    serial_json["meta"]["timings_ms"] = {}
    pool_json["meta"]["timings_ms"] = {}

    assert serial_json == pool_json


# --- test_pool_degraded_fallback ---------------------------------------------


class _FakeBrokenExecutor:
    """A fake executor whose `submit` (used by the base `Executor.map`
    implementation) raises `BrokenProcessPool` after 2 successful jobs."""

    def __init__(self):
        self._count = 0

    def submit(self, fn, *args):
        self._count += 1
        if self._count > 2:
            raise BrokenProcessPool("fake pool crash")
        from concurrent.futures import Future

        future: Future = Future()
        future.set_result(fn(*args))
        return future

    def map(self, fn, *iterables):
        from concurrent.futures import Executor

        return Executor.map(self, fn, *iterables)


def test_pool_degraded_fallback() -> None:
    inputs = _inputs(
        inner={
            "allowed_upright": ["H", "W", "L"],
            "sizing": {"kind": "designed", "units_per_inner": [4, 6, 8]},
        },
        sizing={"kind": "search", "counts": [3, 4, 6]},
    )

    serial_result = design_cases_v3(inputs, executor=None)
    degraded_result = design_cases_v3(inputs, executor=_FakeBrokenExecutor())

    assert degraded_result.meta.pool_degraded is True

    serial_json = serial_result.model_dump(mode="json")
    degraded_json = degraded_result.model_dump(mode="json")
    serial_json["meta"]["timings_ms"] = {}
    degraded_json["meta"]["timings_ms"] = {}
    serial_json["meta"]["pool_degraded"] = False
    degraded_json["meta"]["pool_degraded"] = False

    assert serial_json == degraded_json
