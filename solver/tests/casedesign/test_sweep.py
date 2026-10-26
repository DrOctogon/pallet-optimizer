"""Tests for `sweep.design_cases` (task P6, spec §5.1-§5.5): the full
candidate pipeline composing P1-P4 with the frozen slice-1 solver.
"""

import copy
import json
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import get_context
from pathlib import Path

import pytest
from palletopt_solver import Inputs, solve
from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign import sweep
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.casedesign.sweep import design_cases


def _base() -> dict:
    """Wire Format v2 request matching spec §1 criterion 1/2's worked
    example: product 100x50x200mm H-only, RSC on board C, GMA 48x40 in
    pallet, search count 12."""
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


def _set(data: dict, path: str, value) -> dict:
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value
    return data


def _request(**overrides) -> CaseDesignInputs:
    data = _base()
    for path, value in overrides.items():
        data = _set(data, path, value)
    return CaseDesignInputs.model_validate(data)


# --- criterion 2: worked example -----------------------------------------


def test_criterion2_worked_example():
    inputs = _request()
    result = design_cases(inputs)

    target_key = "rsc|c|4000|2,2,4|0|408000x158000x216000|12|H"
    candidate = next(c for c in result.candidates if c.candidate_key == target_key)

    assert candidate.units_per_pallet == 1224
    assert candidate.pallet.cases_per_layer == 17
    assert candidate.pallet.layers == 6
    assert candidate.pallet.family == "pinwheel"
    assert candidate.pallet.proven_optimal is True


# --- candidates equal a direct solve() call -------------------------------


def test_candidates_equal_direct_solve():
    scenarios = [
        _request(**{"sizing": {"kind": "search", "counts": [12]}, "case.allowed_upright": ["H"]}),
        _request(
            **{
                "sizing": {"kind": "search", "counts": [6, 7, 8]},
                "product.allowed_upright": ["H", "W", "L"],
                "case.allowed_upright": ["H", "W", "L"],
                "pallet": {
                    "name": "EUR-1",
                    "length_mm": 1200.0,
                    "width_mm": 800.0,
                    "height_mm": 144.0,
                    "weight_kg": 20.0,
                },
                "constraints.max_gross_weight_kg": 1500.0,
            }
        ),
        _request(
            **{
                "sizing": {"kind": "library", "case_ids": ["a", "b", "c"]},
                "library_cases": [
                    {
                        "id": "a",
                        "name": "A",
                        "basis": "inside",
                        "dims_mm": {"length": 400.0, "width": 150.0, "height": 200.0},
                        "style": "rsc",
                        "board": {
                            "key": "c",
                            "name": "C flute single wall",
                            "caliper_mm": 4.0,
                            "grammage_gsm": 481.6,
                        },
                        "allowances": {"length_t": 2, "width_t": 2, "height_t": 4},
                        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
                        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
                        "rounding_mm": 1.0,
                    },
                    {
                        "id": "b",
                        "name": "B",
                        "basis": "inside",
                        "dims_mm": {"length": 500.0, "width": 200.0, "height": 200.0},
                        "style": "fol",
                        "board": {
                            "key": "b",
                            "name": "B flute single wall",
                            "caliper_mm": 3.0,
                            "grammage_gsm": 468.4,
                        },
                        "allowances": {"length_t": 2, "width_t": 2, "height_t": 6},
                        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
                        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
                        "rounding_mm": 1.0,
                    },
                    {
                        "id": "c",
                        "name": "C",
                        "basis": "outside",
                        "dims_mm": {"length": 408.0, "width": 158.0, "height": 216.0},
                        "style": "rsc",
                        "board": {
                            "key": "c",
                            "name": "C flute single wall",
                            "caliper_mm": 4.0,
                            "grammage_gsm": 481.6,
                        },
                        "allowances": {"length_t": 2, "width_t": 2, "height_t": 4},
                        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
                        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
                        "rounding_mm": 1.0,
                    },
                ],
            }
        ),
    ]

    for inputs in scenarios:
        result = design_cases(inputs)
        assert result.candidates, "expected at least one pallet-solved candidate"
        for candidate in result.candidates:
            direct = solve(
                Inputs(
                    case=candidate.pallet_case,
                    pallet=inputs.pallet,
                    constraints=inputs.constraints,
                    schema_version=1,
                    mode="single_sku_case",
                ),
                exact_phase=_was_exact(result, candidate),
            )
            first = direct.solutions[0]
            assert candidate.pallet.cases_per_layer == first.cases_per_layer
            assert candidate.pallet.layers == first.layers
            assert candidate.pallet.cases_per_pallet == first.cases_per_pallet
            assert candidate.pallet.upright == first.upright
            assert candidate.pallet.proven_optimal == first.proven_optimal
            assert candidate.units_per_pallet == candidate.units_per_case * first.cases_per_pallet


def _was_exact(result, candidate) -> bool:
    """Candidates ranked <= EXACT_TOP_K are (eventually) exact-solved."""
    ranked = sorted(result.candidates, key=lambda c: c.rank)
    top_keys = {c.candidate_key for c in ranked[: climits.EXACT_TOP_K]}
    return candidate.candidate_key in top_keys


# --- criterion 3: distinct-count dedup ------------------------------------


@pytest.mark.parametrize(
    "dims_mm,expected_distinct",
    [
        ((97.3, 53.7, 211.1), 18),
        ((100.0, 50.0, 200.0), 14),
    ],
)
def test_criterion3_distinct_counts(dims_mm, expected_distinct):
    length, width, height = dims_mm
    inputs = _request(
        **{
            "product.length_mm": length,
            "product.width_mm": width,
            "product.height_mm": height,
            "product.allowed_upright": ["H"],
            "case.allowed_upright": ["H"],
            "sizing": {"kind": "search", "counts": [12]},
        }
    )
    product = sweep.product_like(inputs.product)
    clearance_um = (
        0,
        0,
        0,
    )
    raw = sweep._enumerate(product, clearance_um, inputs.case, inputs.sizing, inputs.library_cases)
    kept = sweep._derive_all(product, inputs.case.allowed_upright, raw)

    assert len(raw) == 36
    assert len(kept) == expected_distinct
    assert len(raw) - len(kept) == 36 - expected_distinct  # duplicates == raw - distinct


# --- fixed sizing: does-not-fit and outside basis -------------------------


def test_fixed_does_not_fit():
    inputs = _request(
        **{
            "product.length_mm": 500.0,
            "product.width_mm": 500.0,
            "product.height_mm": 500.0,
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 400.0, "width": 400.0, "height": 400.0},
            },
        }
    )
    result = design_cases(inputs)
    assert result.candidates == []
    assert result.meta.reason == "PRODUCT_DOES_NOT_FIT"


def test_outside_basis():
    inputs = _request(
        **{
            "sizing": {
                "kind": "fixed",
                "basis": "outside",
                "dims_mm": {"length": 408.0, "width": 158.0, "height": 216.0},
            },
        }
    )
    result = design_cases(inputs)
    assert result.candidates
    assert result.candidates[0].units_per_case == 12
    assert result.candidates[0].inside_mm.length == 400.0
    assert result.candidates[0].inside_mm.width == 150.0
    assert result.candidates[0].inside_mm.height == 200.0


# --- oversized / tiny candidates: excluded, never crash -------------------


def test_oversized_candidate_excluded_not_crash():
    inputs = _request(
        **{
            "product.length_mm": 4000.0,
            "product.width_mm": 4000.0,
            "product.height_mm": 4000.0,
            "product.weight_kg": 500.0,
            "sizing": {"kind": "search", "counts": [500]},
            "constraints.max_gross_weight_kg": 10000.0,
        }
    )
    result = design_cases(inputs)
    assert result.candidates == []
    assert result.excluded
    assert all(e.reason == "PALLET_PROBLEM_TOO_LARGE" for e in result.excluded)


def test_tiny_candidate_excluded_fast():
    inputs = _request(
        **{
            "product.length_mm": 1.0,
            "product.width_mm": 1.0,
            "product.height_mm": 1.0,
            "product.weight_kg": 0.001,
            "sizing": {"kind": "search", "counts": [1]},
        }
    )
    import time

    t0 = time.perf_counter()
    result = design_cases(inputs)
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.0
    assert result.candidates == []
    assert result.excluded
    assert all(e.reason == "PALLET_PROBLEM_TOO_LARGE" for e in result.excluded)


# --- zero pallet solutions: NO_PALLET_FIT exclusion -----------------------


def test_zero_solution_candidate_is_excluded():
    """A Fixed case whose inside dims (3000x3000x300mm) are far larger than
    the GMA pallet footprint (1219.2x1016.0mm), but whose outside dims and
    gross weight stay within slice-1 `Case` field bounds, sails through the
    §4.4 lazy checks and reaches `solve()`, which returns zero solutions.
    That candidate must land in `excluded` with reason `NO_PALLET_FIT`, be
    absent from `candidates`, and not be counted in `meta.solved`."""
    inputs = _request(
        **{
            "sizing": {
                "kind": "fixed",
                "basis": "inside",
                "dims_mm": {"length": 3000.0, "width": 3000.0, "height": 300.0},
            },
        }
    )
    result = design_cases(inputs)

    assert result.candidates == []
    assert result.meta.solved == 0
    no_pallet_fit = [e for e in result.excluded if e.reason == "NO_PALLET_FIT"]
    assert len(no_pallet_fit) == 1
    assert result.meta.excluded_total == 1
    assert all(c.candidate_key != no_pallet_fit[0].candidate_key for c in result.candidates)


def test_zero_solution_candidate_is_excluded_library_mode():
    """Same scenario, but as a library case rather than Fixed sizing."""
    inputs = _request(
        **{
            "sizing": {"kind": "library", "case_ids": ["too-big"]},
            "library_cases": [
                {
                    "id": "too-big",
                    "name": "Too Big",
                    "basis": "inside",
                    "dims_mm": {"length": 3000.0, "width": 3000.0, "height": 300.0},
                    "style": "rsc",
                    "board": {
                        "key": "c",
                        "name": "C flute single wall",
                        "caliper_mm": 4.0,
                        "grammage_gsm": 481.6,
                    },
                    "allowances": {"length_t": 2, "width_t": 2, "height_t": 4},
                    "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
                    "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
                    "rounding_mm": 1.0,
                }
            ],
        }
    )
    result = design_cases(inputs)

    assert result.candidates == []
    assert result.meta.solved == 0
    no_pallet_fit = [e for e in result.excluded if e.reason == "NO_PALLET_FIT"]
    assert len(no_pallet_fit) == 1
    assert result.meta.excluded_total == 1


# --- static solve set and search completeness -----------------------------


def test_static_solve_set_and_search_complete(monkeypatch):
    monkeypatch.setattr(climits, "MAX_PALLET_SOLVES", 3)
    inputs = _request(
        **{
            "sizing": {"kind": "search", "counts": [6, 8, 10, 12]},
        }
    )
    result = design_cases(inputs)

    assert result.meta.solved == 3

    # Hand-compute §5.1 step 9 from the result's own numbers.
    not_solved = result.meta.not_solved
    if not_solved == 0:
        expected_complete = True
    elif result.candidates:
        expected_complete = result.meta.best_unsolved_bound < result.candidates[-1].units_per_pallet
    else:
        expected_complete = False
    assert result.meta.search_complete == expected_complete


# --- exact phase: top-K gets exact_phase=True -----------------------------


def test_exact_top_k_rounds(monkeypatch):
    calls: list[tuple[str, bool]] = []
    original_solve_job = sweep.solve_job

    def spy(inputs_json: str, exact: bool, layer_cache=None) -> str:
        request = Inputs.model_validate_json(inputs_json)
        calls.append((request.case.model_dump_json(), exact))
        return original_solve_job(inputs_json, exact, layer_cache)

    monkeypatch.setattr(sweep, "solve_job", spy)

    inputs = _request(**{"sizing": {"kind": "search", "counts": [6, 8, 10, 12, 14, 16]}})
    result = design_cases(inputs)

    exact_true_cases = {case_json for case_json, exact in calls if exact}
    ranked = sorted(result.candidates, key=lambda c: c.rank)
    top10 = ranked[: climits.EXACT_TOP_K]
    for candidate in top10:
        case_json = candidate.pallet_case.model_dump_json()
        assert case_json in exact_true_cases


# --- proven_optimal passthrough outside the top-K -------------------------


def test_proven_passthrough_outside_top_k(monkeypatch):
    monkeypatch.setattr(climits, "EXACT_TOP_K", 1)
    inputs = _request(**{"sizing": {"kind": "search", "counts": [6, 8, 10, 12]}})
    result = design_cases(inputs)

    ranked = sorted(result.candidates, key=lambda c: c.rank)
    assert len(ranked) >= 2
    rank2 = ranked[1]
    if rank2.pallet.proven_optimal:
        assert "PALLET_NOT_PROVEN" not in rank2.warnings


# --- library allowances: null resolves to style default -------------------


def _library_case(**overrides) -> dict:
    data = {
        "id": "lib1",
        "name": "Lib Case",
        "basis": "inside",
        "dims_mm": {"length": 400.0, "width": 150.0, "height": 200.0},
        "style": "rsc",
        "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
        "allowances": {"length_t": 2, "width_t": 2, "height_t": 4},
        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
        "rounding_mm": 1.0,
    }
    data.update(overrides)
    return data


def test_library_allowances_null_equals_explicit_defaults():
    """`LibraryCase.allowances = null` must resolve to the style's default
    allowances (spec §11a; `catalog.resolve_allowances` semantics) — the
    RSC default is `{length_t: 2, width_t: 2, height_t: 4}`, exactly the
    explicit value used elsewhere in this file's library-mode cases."""
    explicit = _request(
        **{
            "sizing": {"kind": "library", "case_ids": ["lib1"]},
            "library_cases": [_library_case()],
        }
    )
    nullable = _request(
        **{
            "sizing": {"kind": "library", "case_ids": ["lib1"]},
            "library_cases": [_library_case(allowances=None)],
        }
    )

    explicit_result = design_cases(explicit)
    nullable_result = design_cases(nullable)

    explicit_json = explicit_result.model_dump(mode="json")
    nullable_json = nullable_result.model_dump(mode="json")
    explicit_json["meta"]["timings_ms"] = {}
    nullable_json["meta"]["timings_ms"] = {}

    assert explicit_json == nullable_json
    assert explicit_result.candidates, "expected at least one candidate to compare"


# --- determinism: pool vs serial -------------------------------------------


def test_determinism_pool_vs_serial():
    inputs = _request(**{"sizing": {"kind": "search", "counts": [6, 7, 8, 9]}})

    serial_result = design_cases(inputs, executor=None)
    ctx = get_context("spawn")
    with ProcessPoolExecutor(max_workers=2, mp_context=ctx) as executor:
        pool_result = design_cases(inputs, executor=executor)

    serial_json = serial_result.model_dump(mode="json")
    pool_json = pool_result.model_dump(mode="json")
    serial_json["meta"]["timings_ms"] = {}
    pool_json["meta"]["timings_ms"] = {}

    assert serial_json == pool_json


# --- pool degraded fallback -------------------------------------------------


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


def test_pool_degraded_fallback():
    inputs = _request(**{"sizing": {"kind": "search", "counts": [6, 7, 8, 9]}})

    serial_result = design_cases(inputs, executor=None)
    degraded_result = design_cases(inputs, executor=_FakeBrokenExecutor())

    assert degraded_result.meta.pool_degraded is True

    serial_json = serial_result.model_dump(mode="json")
    degraded_json = degraded_result.model_dump(mode="json")
    serial_json["meta"]["timings_ms"] = {}
    degraded_json["meta"]["timings_ms"] = {}
    serial_json["meta"]["pool_degraded"] = False
    degraded_json["meta"]["pool_degraded"] = False

    assert serial_json == degraded_json


# --- regression: v2 timings_ms key order (controller finding, "bound") -----

_CONTRACT_V2_RESULT = (
    Path(__file__).resolve().parents[3] / "docs" / "contract" / "case-design-result.v2.example.json"
)


def test_timings_ms_key_order_matches_v2_contract_example():
    """Commit ee10995's seam refactor dropped `timings_ms["bound"]` from the
    v2 `design_cases` result (goldens zero timings_ms entirely, so the drop
    went unnoticed). The frozen v2 contract example pins the key order:
    enumerate, bound, solve, exact, total."""
    expected_keys = list(json.loads(_CONTRACT_V2_RESULT.read_text())["meta"]["timings_ms"].keys())

    result = design_cases(_request())

    assert (
        list(result.meta.timings_ms.keys())
        == expected_keys
        == [
            "enumerate",
            "bound",
            "solve",
            "exact",
            "total",
        ]
    )
