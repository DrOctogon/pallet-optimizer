"""Hypothesis property suite over the finished solver (task-11-brief.md
step 2): geometric validity, metric consistency, the proven-optimal
guarantee, determinism, and the column lower bound, across randomised
pallet/case/constraint inputs.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from conftest import make_inputs  # noqa: E402
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from palletopt_solver import Inputs, solve  # noqa: E402
from palletopt_solver.geometry import rects_overlap  # noqa: E402
from palletopt_solver.units import q  # noqa: E402

ALL_UPRIGHTS = ("H", "W", "L")


@st.composite
def solver_inputs(draw: st.DrawFn) -> Inputs:
    """Random, cross-field-valid `Inputs` (task-11-brief.md step 2). Cross-
    field rules (max_load_height_mm > pallet height, max_gross_weight_kg >
    pallet weight) hold by construction: the max is always pallet + a
    strictly positive extra."""
    pallet_l = draw(st.floats(min_value=300, max_value=1300, allow_nan=False))
    pallet_w = draw(st.floats(min_value=300, max_value=pallet_l, allow_nan=False))
    pallet_h = draw(st.floats(min_value=100, max_value=200, allow_nan=False))
    pallet_weight = draw(st.floats(min_value=0, max_value=40, allow_nan=False))

    # Case-dimension floor raised above the brief's literal 100mm (ruling g):
    # keeps raster-point counts (and so per-example runtime) small without
    # reducing max_examples below 40.
    case_l = draw(st.floats(min_value=150, max_value=600, allow_nan=False))
    case_w = draw(st.floats(min_value=150, max_value=600, allow_nan=False))
    case_h = draw(st.floats(min_value=150, max_value=600, allow_nan=False))
    case_weight = draw(st.floats(min_value=0.5, max_value=40, allow_nan=False))

    uprights = draw(st.lists(st.sampled_from(ALL_UPRIGHTS), min_size=1, max_size=3, unique=True))

    max_height_extra = draw(st.floats(min_value=300, max_value=2500, allow_nan=False))
    max_gross_extra = draw(st.floats(min_value=50, max_value=2000, allow_nan=False))

    overhang_l = draw(st.floats(min_value=0, max_value=30, allow_nan=False))
    overhang_w = draw(st.floats(min_value=0, max_value=30, allow_nan=False))

    underhang_l = draw(st.one_of(st.none(), st.floats(min_value=0, max_value=200, allow_nan=False)))
    underhang_w = draw(st.one_of(st.none(), st.floats(min_value=0, max_value=200, allow_nan=False)))

    return make_inputs(
        **{
            "pallet.length_mm": pallet_l,
            "pallet.width_mm": pallet_w,
            "pallet.height_mm": pallet_h,
            "pallet.weight_kg": pallet_weight,
            "case.length_mm": case_l,
            "case.width_mm": case_w,
            "case.height_mm": case_h,
            "case.weight_kg": case_weight,
            "case.allowed_upright": uprights,
            "constraints.max_load_height_mm": pallet_h + max_height_extra,
            "constraints.max_gross_weight_kg": pallet_weight + max_gross_extra,
            "constraints.max_overhang_mm.length": overhang_l,
            "constraints.max_overhang_mm.width": overhang_w,
            "constraints.max_underhang_mm.length": underhang_l,
            "constraints.max_underhang_mm.width": underhang_w,
        }
    )


def _assert_valid_layer(
    placements: list,
    oh_l_um: int,
    oh_w_um: int,
    pallet_l_um: int,
    pallet_w_um: int,
    cases_per_layer: int,
) -> None:
    """Shared per-layer check (review finding #1, task-11-review.md): pairwise
    non-overlap, inside the overhang-extended container (integer
    micrometres), and placement count matches `cases_per_layer`. Applied to
    both `layer_a` and `layer_b` so interlock's second layer gets the same
    overlap coverage as column's single layer.
    """
    rects = [(q(p.x_mm), q(p.y_mm), q(p.dx_mm), q(p.dy_mm)) for p in placements]

    for i, r in enumerate(rects):
        for s in rects[i + 1 :]:
            assert not rects_overlap(r, s)

    for x, y, dx, dy in rects:
        assert x >= -oh_l_um and x + dx <= pallet_l_um + oh_l_um
        assert y >= -oh_w_um and y + dy <= pallet_w_um + oh_w_um

    assert len(rects) == cases_per_layer


def _footprint(req: Inputs, upright: str) -> tuple[int, int, int]:
    """Upright -> (a, b, h) in micrometres, computed independently of the
    solver's internal `_footprint` (spec §4.2): H -> (L, W, H); W -> (L, H,
    W); L -> (W, H, L)."""
    length, width, height = q(req.case.length_mm), q(req.case.width_mm), q(req.case.height_mm)
    if upright == "H":
        return length, width, height
    if upright == "W":
        return length, height, width
    return width, height, length  # "L"


@given(req=solver_inputs())
# suppress_health_check: not in the controller ruling (max_examples=60,
# deadline=None, derandomize=True) but accepted per task-11-review.md minor
# finding #2 — strategy construction (building a cross-field-valid Inputs)
# is itself slow enough to otherwise trip Hypothesis's too_slow health check.
@settings(max_examples=60, deadline=None, derandomize=True, suppress_health_check=[HealthCheck.too_slow])
def test_solutions_satisfy_geometry_and_metric_invariants(req: Inputs) -> None:
    result = solve(req)

    oh_l_um = q(req.constraints.max_overhang_mm.length)
    oh_w_um = q(req.constraints.max_overhang_mm.width)
    pallet_l_um = q(req.pallet.length_mm)
    pallet_w_um = q(req.pallet.width_mm)

    best_per_upright: dict[str, int] = {}

    for sol in result.solutions:
        # layer_a: pairwise non-overlap, in-bounds, count == cases_per_layer.
        _assert_valid_layer(sol.layer_a, oh_l_um, oh_w_um, pallet_l_um, pallet_w_um, sol.cases_per_layer)
        # layer_b (interlock only): same checks — review finding #1.
        if sol.layer_b is not None:
            _assert_valid_layer(sol.layer_b, oh_l_um, oh_w_um, pallet_l_um, pallet_w_um, sol.cases_per_layer)

        assert sol.cases_per_layer <= sol.layer_upper_bound
        assert sol.load_height_mm <= req.constraints.max_load_height_mm
        assert sol.gross_weight_kg <= req.constraints.max_gross_weight_kg
        assert sol.cases_per_pallet == sol.cases_per_layer * sol.layers
        assert sol.overhang_mm.length <= req.constraints.max_overhang_mm.length
        assert sol.overhang_mm.width <= req.constraints.max_overhang_mm.width

        best_per_upright[sol.upright] = max(best_per_upright.get(sol.upright, 0), sol.cases_per_layer)

    # Proven ⇒ no same-upright solution has more cases per layer.
    for sol in result.solutions:
        if sol.proven_optimal:
            assert sol.cases_per_layer >= best_per_upright[sol.upright]

    # Best >= column count, per upright with surviving solutions, skipped
    # when underhang filtering could have hidden the column layout.
    underhang_set = (
        req.constraints.max_underhang_mm.length is not None
        or req.constraints.max_underhang_mm.width is not None
    )
    if not underhang_set:
        oh_l_total_um = 2 * oh_l_um
        oh_w_total_um = 2 * oh_w_um
        Lc = pallet_l_um + oh_l_total_um
        Wc = pallet_w_um + oh_w_total_um
        for upright, best in best_per_upright.items():
            a, b, _h = _footprint(req, upright)
            column_count = max((Lc // a) * (Wc // b), (Lc // b) * (Wc // a))
            assert column_count <= best


@given(req=solver_inputs())
# suppress_health_check: see comment on the first @settings above.
@settings(max_examples=60, deadline=None, derandomize=True, suppress_health_check=[HealthCheck.too_slow])
def test_solve_is_deterministic(req: Inputs) -> None:
    a = solve(req).model_dump()
    b = solve(req).model_dump()
    a["meta"].pop("timings_ms")
    b["meta"].pop("timings_ms")
    assert a == b


def test_interlock_solutions_satisfy_layer_invariants() -> None:
    """Deterministic (non-Hypothesis) coverage check for review finding #1's
    fix: solves the criterion-1 inputs (conftest.make_inputs, task-10-brief.md)
    with all three uprights allowed, runs `_assert_valid_layer` against
    layer_a and layer_b of every returned solution, and asserts at least one
    solution is a genuine interlock (stack_mode == "interlock") so the
    layer_b branch of the helper is actually exercised here — not just by
    whichever Hypothesis examples happen to land on interlock.

    test_acceptance.test_criterion3a_interlock already shows these criterion-1
    inputs produce an "H|two_block|interlock" solution with upright H alone,
    so allowing H/W/L here is expected to retain at least that one.
    """
    req = make_inputs(**{"case.allowed_upright": ["H", "W", "L"]})
    result = solve(req)
    assert result.solutions, "expected at least one solution"

    oh_l_um = q(req.constraints.max_overhang_mm.length)
    oh_w_um = q(req.constraints.max_overhang_mm.width)
    pallet_l_um = q(req.pallet.length_mm)
    pallet_w_um = q(req.pallet.width_mm)

    for sol in result.solutions:
        _assert_valid_layer(sol.layer_a, oh_l_um, oh_w_um, pallet_l_um, pallet_w_um, sol.cases_per_layer)
        if sol.layer_b is not None:
            _assert_valid_layer(sol.layer_b, oh_l_um, oh_w_um, pallet_l_um, pallet_w_um, sol.cases_per_layer)

    assert any(sol.stack_mode == "interlock" for sol in result.solutions)
