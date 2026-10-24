"""Independent oracles for inner cartons (task I4), written from the wire
result only: spec §4.3-4.5, §5.1-5.4 and success criteria 1-3.

This module never imports `innerdesign.inner` or `innerdesign.sweep`
internals -- every check below is a plain function over primitive values
(ints, floats, tuples of role letters), re-derived from the spec text
rather than reused from the implementation. `design_cases_v3` itself
(task I5, not yet landed) is imported lazily inside the test functions
that call it, so the rest of this file -- in particular the fixture-based
sanity/sabotage tests for each oracle helper below -- collects and runs
today; the controller re-runs the I5-dependent tests once I5 lands.

Four independent oracles, one per criterion/identity:

1. `_units_per_pallet_identity` (criterion 2): `units_per_pallet ==
   units_per_inner * inners_per_case * cases_per_pallet`, with
   `cases_per_pallet` taken from a direct slice 1 `solve()` of the
   candidate's own `pallet_case` (never read off the candidate's own
   `pallet.cases_per_pallet` for this half of the check).
2. `_grid_rebuild_ok` + `_vertical_product_role` (criterion 3): rebuild
   both packing levels from `arrangement`/`case_arrangement` alone
   (grid x dims-by-role + clearance vs. inside, §4.3-4.5), and the
   product's vertical dimension composed through both levels (§4.3).
3. `_brute_three_level_pairs` (+ `_vertical_product_role`): a from-spec
   6x6x6 enumeration of every product-in-inner x inner-in-case x
   case-on-pallet rotation, independent of
   `casedesign.arrange.allowed_case_uprights` /
   `innerdesign.inner.effective_inner_uprights`.
4. `_board_weight_identity` (spec §5.3): `board_weight_per_unit_g ==
   paperboard_weight_per_unit_g + corrugated_weight_per_unit_g`.

Sabotage evidence for each of the four is recorded in
`task-I4-report.md` (edit the helper's formula, run, see the fixture
test fail, revert, run again, see it pass -- never via git
stash/reset, per global-constraints.md).

Per R9 (global-constraints.md), the two orientation-composition tests
use `_small_pallet_fixture` (a distinct-dims 60x40x30mm product on a
small custom 400x300mm pallet, 300mm max load height) instead of a
30x20x10mm product on the full GMA pallet, so every `design_cases_v3`
call here stays well under R9's 2s serial budget.

Fix round 1 (I4): the first small-pallet fixture (600x400mm pallet,
400mm load height) kept the *average* Hypothesis call fast (33s/50
examples) but individual calls with every upright set wide open (the
combination the brief's bruteforce test exists to exercise) still took
2.7-4.2s -- `exact_phase`'s CP-SAT model scales with cases-per-pallet,
and a loose 600x400 pallet around a tiny 60x40x30mm case produces a
few hundred cases per pallet. Shrinking the pallet to 400x300mm/300mm
load height (still >= the R9-suggested minimum, still holding a whole
number of cases at every orientation) cuts the worst single call to
~0.3-0.7s (measured over all 27 upright-set-size combinations) while
still reaching every one of the 9 `(inner upright, case upright)`
pairs on the widened [2, 4] sweep used by the equality test below.
"""

from __future__ import annotations

import copy
import itertools

from hypothesis import given, settings
from hypothesis import strategies as st
from palletopt_solver import Inputs, solve
from palletopt_solver.innerdesign.models import CaseDesignInputsV3

_HYPOTHESIS_SETTINGS = {"deadline": None, "derandomize": True}

_ROLES = ("L", "W", "H")
_ROLE_INDEX = {"L": 0, "W": 1, "H": 2}
_UPRIGHTS = ("H", "W", "L")


# ===========================================================================
# Pure oracle helpers -- no production code imported beyond primitives
# ===========================================================================


def _units_per_pallet_identity(
    units_per_inner: int, inners_per_case: int, cases_per_pallet: int, units_per_pallet: int
) -> bool:
    """Criterion 2: `units_per_pallet == units_per_inner * inners_per_case
    * cases_per_pallet`."""
    return units_per_pallet == units_per_inner * inners_per_case * cases_per_pallet


def _grid_rebuild_ok(
    nx: int,
    ny: int,
    nz: int,
    axes: list[str] | tuple[str, str, str],
    dims_by_role: dict,
    clearance: tuple,
    inside: tuple,
    *,
    exact: bool,
    tol: float = 1e-6,
) -> bool:
    """Criterion 3: for each of the three grid axes, `count * dim(role on
    that axis) + clearance <= inside` (never exceeding the inside box);
    `exact=True` additionally requires equality (within `tol`) -- the
    case the spec derives `inside` straight from the grid (§4.4, and
    always true for the case level per Phase 2 §4.3); `exact=False`
    allows slack (a Fixed inner's user-entered box, §4.5/R2)."""
    counts = (nx, ny, nz)
    for i in range(3):
        needed = counts[i] * dims_by_role[axes[i]] + clearance[i]
        if needed > inside[i] + tol:
            return False
        if exact and abs(needed - inside[i]) > tol:
            return False
    return True


def _vertical_product_role(
    product_axes: list[str] | tuple[str, str, str],
    inner_axes: list[str] | tuple[str, str, str],
    case_upright: str,
) -> str:
    """The product's own dimension (L/W/H) that ends up vertical when the
    case stands on `case_upright`, composed through both packing levels
    (spec §4.3 "Case on the pallet"): `case_upright` names the case's own
    axis that's now vertical; `inner_axes` says which inner role sits on
    that case axis; `product_axes` says which product role sits on that
    inner axis."""
    inner_role_at_case_vertical = inner_axes[_ROLE_INDEX[case_upright]]
    return product_axes[_ROLE_INDEX[inner_role_at_case_vertical]]


def _board_weight_identity(
    board_weight_per_unit_g: float,
    paperboard_weight_per_unit_g: float,
    corrugated_weight_per_unit_g: float,
    tol: float = 1e-6,
) -> bool:
    """Spec §5.3: `board_weight_per_unit_g` is the sum of the paperboard
    (inner) and corrugated (case) per-unit weights."""
    return abs(board_weight_per_unit_g - (paperboard_weight_per_unit_g + corrugated_weight_per_unit_g)) <= tol


def _brute_three_level_pairs(
    product_allowed: set[str], inner_allowed: set[str], case_allowed: set[str]
) -> set[tuple[str, str]]:
    """Every `(inner_upright, case_upright)` pair reachable by some
    product-in-inner orientation and inner-in-case orientation, by a
    literal 6x6x6 enumeration of every permutation of (L, W, H) at each
    of the three packing levels (spec §4.3's three composed orientation
    rules), independent of `casedesign.arrange.allowed_case_uprights`
    and `innerdesign.inner.effective_inner_uprights`.

    - `product_axes` (level 1, product-in-inner) must land the product's
      own dimension that's vertical *inside the inner* (`product_axes[2]`)
      in `product_allowed` -- the inner shape must exist at all (§4.2).
    - `inner_axes` (level 2, inner-in-case) fixes `inner_upright =
      inner_axes[2]` (the inner role vertical inside the case); that
      upright must be in `inner_allowed`, and the product role composed
      through it (`product_axes[idx(inner_upright)]`) must be in
      `product_allowed` (§4.3 "inner in the case").
    - `case_axes` (level 3, case-on-pallet) only contributes
      `case_upright = case_axes[2]`; it must be in `case_allowed`, and
      the product role composed through *both* levels
      (`_vertical_product_role`) must be in `product_allowed` (§4.3
      "case on the pallet").
    """
    pairs: set[tuple[str, str]] = set()
    for product_axes in itertools.permutations(_ROLES):
        if product_axes[2] not in product_allowed:
            continue
        for inner_axes in itertools.permutations(_ROLES):
            inner_upright = inner_axes[2]
            if inner_upright not in inner_allowed:
                continue
            if product_axes[_ROLE_INDEX[inner_upright]] not in product_allowed:
                continue
            for case_axes in itertools.permutations(_ROLES):
                case_upright = case_axes[2]
                if case_upright not in case_allowed:
                    continue
                vertical_role = _vertical_product_role(product_axes, inner_axes, case_upright)
                if vertical_role not in product_allowed:
                    continue
                pairs.add((inner_upright, case_upright))
    return pairs


# ===========================================================================
# Fixture tests for the oracle helpers themselves (run today, no I5 needed)
# ===========================================================================


def test_units_identity_helper_true_and_false_on_hand_values():
    assert _units_per_pallet_identity(6, 4, 21, 504) is True
    assert _units_per_pallet_identity(6, 4, 21, 503) is False


def test_grid_rebuild_helper_matches_criterion1_worked_example():
    """3x2x1 of 100x50x200mm, clearance 1mm -> inside 301x101x201mm
    exactly (spec §1 criterion 1 / §4.4 worked check)."""
    dims_by_role = {"L": 100.0, "W": 50.0, "H": 200.0}
    axes = ("L", "W", "H")
    clearance = (1.0, 1.0, 1.0)
    inside = (301.0, 101.0, 201.0)
    assert _grid_rebuild_ok(3, 2, 1, axes, dims_by_role, clearance, inside, exact=True)

    # A looser (Fixed-inner-style, R2) box with slack on the length axis
    # still satisfies the non-exceeding check, but not equality.
    loose_inside = (310.0, 101.0, 201.0)
    assert _grid_rebuild_ok(3, 2, 1, axes, dims_by_role, clearance, loose_inside, exact=False)
    assert not _grid_rebuild_ok(3, 2, 1, axes, dims_by_role, clearance, loose_inside, exact=True)

    # A box too tight to actually hold the grid fails even the loose check.
    too_tight = (300.0, 101.0, 201.0)
    assert not _grid_rebuild_ok(3, 2, 1, axes, dims_by_role, clearance, too_tight, exact=False)


def test_vertical_product_role_hand_computed():
    """Hand-worked composition (module docstring derivation): product's
    W sits on the inner's L axis, which is the inner's resting
    (case-z) axis -- so with the case standing normally (upright H),
    the product's W ends up vertical overall; tipped onto L or W, the
    composition instead surfaces the product's H or L dimension."""
    product_axes = ("W", "L", "H")
    inner_axes = ("H", "W", "L")
    assert _vertical_product_role(product_axes, inner_axes, "H") == "W"
    assert _vertical_product_role(product_axes, inner_axes, "L") == "H"
    assert _vertical_product_role(product_axes, inner_axes, "W") == "L"


def test_board_weight_identity_helper_matches_criterion1():
    # §4.4 worked check: 141.191g over 6 units -> 23.531833...g/unit
    # paperboard, plus a nonzero corrugated share so the sum (not just
    # equal-to-either-term) formula is actually exercised.
    assert _board_weight_identity(40.0, 23.531833333333334, 16.468166666666666)
    assert not _board_weight_identity(40.0, 23.531833333333334, 1.0)


def test_brute_three_level_pairs_matches_hand_example():
    """Product upright H only: physically, only (inner upright H, case
    upright H) ever composes back to an allowed product dimension
    (worked by hand in the module docstring)."""
    assert _brute_three_level_pairs({"H"}, {"H", "W", "L"}, {"H", "W", "L"}) == {("H", "H")}


def test_brute_three_level_pairs_full_sets_give_every_combination():
    assert _brute_three_level_pairs({"H", "W", "L"}, {"H", "W", "L"}, {"H", "W", "L"}) == {
        (u1, u2) for u1 in _UPRIGHTS for u2 in _UPRIGHTS
    }


# ===========================================================================
# Request builders (v3 wire dicts; validated with pydantic today even
# though `design_cases_v3` isn't landed yet)
# ===========================================================================


def _set(data: dict, path: str, value) -> dict:
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value
    return data


def _base_designed() -> dict:
    """Designed inner, upright-only everywhere (product, inner and case
    each allow only H): spec §1 criterion 1's product (100x50x200mm),
    SBS 18pt RTE inner, RSC C-flute case, GMA pallet. `inner.sizing` and
    `sizing` (the case level, meaning inners per case) are overridden
    per sweep."""
    return {
        "schema_version": 3,
        "mode": "case_design",
        "product": {
            "length_mm": 100.0,
            "width_mm": 50.0,
            "height_mm": 200.0,
            "weight_kg": 0.5,
            "allowed_upright": ["H"],
        },
        "case": {
            "style": "rsc",
            "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
            "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
            "rounding_mm": 1.0,
            "allowed_upright": ["H"],
        },
        "sizing": {"kind": "search", "counts": [4]},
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
        },
        "inner": {
            "style": "rte",
            "board": {"key": "sbs-18", "name": "SBS 18 pt", "caliper_mm": 0.457, "grammage_gsm": 396.0},
            "blank": {"glue_mm": 15.0, "tuck_mm": 15.0},
            "clearance_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
            "allowed_upright": ["H"],
            "sizing": {"kind": "designed", "units_per_inner": [6]},
        },
    }


def _base_fixed() -> dict:
    """Fixed inner, exactly the spec §1 criterion 1 worked example:
    inside 301x101x201mm, 6 units, SBS 18pt RTE, glue/tuck 15mm. `sizing`
    (the case level) is overridden per sweep."""
    data = _base_designed()
    data = _set(
        data,
        "inner.sizing",
        {
            "kind": "fixed",
            "basis": "inside",
            "dims_mm": {"length": 301.0, "width": 101.0, "height": 201.0},
            "units": 6,
        },
    )
    return _set(data, "inner.allowed_upright", ["H", "W", "L"])


def _small_pallet_fixture(data: dict, product_dims_mm: tuple[float, float, float]) -> dict:
    """R9 (slow oracle fixtures, global-constraints.md): swap in a product
    with distinct dims >= 30mm per side and a small custom pallet (400 x
    300mm, 300mm max load height) in place of the full GMA pallet, so a
    single `design_cases_v3` call stays well under R9's 2s serial budget
    (measured: worst of 27 upright-set-size combinations ~0.31s for the
    single-shape Hypothesis fixture, ~0.4-0.7s for the wider [2, 4]
    multi-shape sweep below, vs. 2.7-4.2s on an earlier, looser 600x400mm
    pallet and 2-280s+ on the original 30x20x10mm product / full GMA
    pallet -- see task-I4-report.md's "Fix round 1" note and task-I5-report.md's
    performance finding). Orientation coverage is unaffected: all three
    product dimensions stay distinct so composed orientation still
    matters, and the 400x300mm pallet still realizes every one of the 9
    `(inner upright, case upright)` pairs on the widened sweep.
    """
    length_mm, width_mm, height_mm = product_dims_mm
    data = copy.deepcopy(data)
    data["product"] = {
        "length_mm": length_mm,
        "width_mm": width_mm,
        "height_mm": height_mm,
        "weight_kg": 0.01,
        "allowed_upright": data["product"]["allowed_upright"],
    }
    data["pallet"] = {
        "name": "Custom 400x300",
        "length_mm": 400.0,
        "width_mm": 300.0,
        "height_mm": 150.0,
        "weight_kg": 20.0,
    }
    data = _set(data, "constraints.max_load_height_mm", 300.0)
    return data


def _library_case(case_id: str, length_mm: float, width_mm: float, height_mm: float) -> dict:
    """A Fixed-basis RSC library case sized to hold a whole number of
    the criterion-1 Fixed inner's outside box (301.914x101.914x201.914mm)."""
    return {
        "id": case_id,
        "name": case_id,
        "basis": "inside",
        "dims_mm": {"length": length_mm, "width": width_mm, "height": height_mm},
        "style": "rsc",
        "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
        "rounding_mm": 1.0,
    }


def _criterion2_sweeps() -> list[tuple[str, CaseDesignInputsV3]]:
    """The brief's 4 sweeps for `test_criterion2_units_identity`."""
    six_by_four_upright = CaseDesignInputsV3.model_validate(_base_designed())

    units_by_inners_upright = CaseDesignInputsV3.model_validate(
        _set(
            _set(_base_designed(), "inner.sizing", {"kind": "designed", "units_per_inner": [2, 3, 4, 6]}),
            "sizing",
            {"kind": "search", "counts": [2, 3, 4, 5, 6]},
        )
    )

    fixed_search_2_to_8 = CaseDesignInputsV3.model_validate(
        _set(_base_fixed(), "sizing", {"kind": "search", "counts": [2, 3, 4, 5, 6, 7, 8]})
    )

    fixed_my_cases_3 = CaseDesignInputsV3.model_validate(
        _set(
            _set(
                _base_fixed(),
                "sizing",
                {"kind": "library", "case_ids": ["a", "b", "c"]},
            ),
            "library_cases",
            [
                _library_case("a", 610.0, 210.0, 210.0),
                _library_case("b", 910.0, 210.0, 210.0),
                _library_case("c", 610.0, 210.0, 410.0),
            ],
        )
    )

    return [
        ("6 units/inner x 4 inners/case, upright", six_by_four_upright),
        ("units {2,3,4,6} x inners 2-6, upright", units_by_inners_upright),
        ("Fixed inner + Search 2-8", fixed_search_2_to_8),
        ("Fixed inner + My cases, 3 cases", fixed_my_cases_3),
    ]


# ===========================================================================
# Criterion 2: units-per-pallet identity, cases_per_pallet via direct solve
# ===========================================================================


def test_criterion2_units_identity():
    """Spec §1 criterion 2, over the brief's 4 sweeps: every candidate's
    `units_per_pallet == units_per_inner * inners_per_case *
    cases_per_pallet`, with `cases_per_pallet` taken from a direct
    slice 1 `solve()` of the candidate's own `pallet_case` (exact phase
    for rank <= 10, as Phase 2) -- never from the candidate's own
    `pallet.cases_per_pallet` on that side of the equation."""
    from palletopt_solver.innerdesign import design_cases_v3  # noqa: PLC0415 (awaits I5)

    for label, inputs in _criterion2_sweeps():
        result = design_cases_v3(inputs)
        assert result.candidates, f"expected at least one ranked candidate for {label!r}"
        for candidate in result.candidates:
            assert candidate.inner is not None
            direct = solve(
                Inputs(
                    schema_version=1,
                    mode="single_sku_case",
                    case=candidate.pallet_case,
                    pallet=inputs.pallet,
                    constraints=inputs.constraints,
                ),
                exact_phase=candidate.rank <= 10,
            )
            assert direct.solutions, f"{label}: {candidate.candidate_key} has no direct solve solution"
            cases_per_pallet = direct.solutions[0].cases_per_pallet
            assert _units_per_pallet_identity(
                candidate.inner.arrangement.units,
                candidate.inners_per_case,
                cases_per_pallet,
                candidate.units_per_pallet,
            ), f"{label}: {candidate.candidate_key} fails the units-per-pallet identity"


# ===========================================================================
# Criterion 3: two-level arrangement rebuild + vertical dimension
# ===========================================================================


def test_criterion3_two_level_rebuild():
    """Spec §1 criterion 3: rebuild, from the result alone, (a) the
    products in each inner (`arrangement` x product dims by
    `product_axes` + inner clearance, equality only when the inner is
    Designed -- a Fixed inner keeps the user's box, R2); (b) the inners
    in each case (`case_arrangement` x inner outside dims by
    `inner_axes` + case clearance, always equal to the case inside, as
    Phase 2 §4.3 always re-derives it from the grid); and (c) the
    product's vertical dimension through both levels is in
    `product.allowed_upright`."""
    from palletopt_solver.innerdesign import design_cases_v3  # noqa: PLC0415 (awaits I5)

    designed_inputs = CaseDesignInputsV3.model_validate(
        _set(_base_designed(), "inner.sizing", {"kind": "designed", "units_per_inner": [2, 6]})
    )
    fixed_inputs = CaseDesignInputsV3.model_validate(
        _set(_base_fixed(), "sizing", {"kind": "search", "counts": [2, 4]})
    )

    for inputs in (designed_inputs, fixed_inputs):
        result = design_cases_v3(inputs)
        assert result.candidates
        product = inputs.product
        product_dims_by_role = {"L": product.length_mm, "W": product.width_mm, "H": product.height_mm}
        inner_clearance = (
            inputs.inner.clearance_mm.length,
            inputs.inner.clearance_mm.width,
            inputs.inner.clearance_mm.height,
        )
        case_clearance = (inputs.clearance.length_mm, inputs.clearance.width_mm, inputs.clearance.height_mm)

        for candidate in result.candidates:
            inner = candidate.inner
            assert inner is not None
            arrangement = inner.arrangement

            # (a) products in the inner.
            inner_inside = (inner.inside_mm.length, inner.inside_mm.width, inner.inside_mm.height)
            assert _grid_rebuild_ok(
                arrangement.nx,
                arrangement.ny,
                arrangement.nz,
                arrangement.product_axes,
                product_dims_by_role,
                inner_clearance,
                inner_inside,
                exact=(inner.source == "designed"),
            ), f"{candidate.candidate_key}: product-in-inner rebuild failed"

            # (b) inners in the case.
            inner_outside_by_role = {
                "L": inner.outside_mm.length,
                "W": inner.outside_mm.width,
                "H": inner.outside_mm.height,
            }
            case_inside = (candidate.inside_mm.length, candidate.inside_mm.width, candidate.inside_mm.height)
            case_arrangement = candidate.case_arrangement
            assert _grid_rebuild_ok(
                case_arrangement.nx,
                case_arrangement.ny,
                case_arrangement.nz,
                case_arrangement.inner_axes,
                inner_outside_by_role,
                case_clearance,
                case_inside,
                exact=True,
            ), f"{candidate.candidate_key}: inner-in-case rebuild failed"

            # (c) vertical dimension through both levels.
            vertical_role = _vertical_product_role(
                arrangement.product_axes, case_arrangement.inner_axes, candidate.pallet.upright
            )
            assert vertical_role in product.allowed_upright, (
                f"{candidate.candidate_key}: vertical dimension {vertical_role!r} not in "
                f"{product.allowed_upright!r}"
            )


# ===========================================================================
# Orientation composition: 6x6x6 brute force vs. the real result
# ===========================================================================


@given(
    product_allowed=st.sets(st.sampled_from(_UPRIGHTS), min_size=1),
    inner_allowed=st.sets(st.sampled_from(_UPRIGHTS), min_size=1),
    case_allowed=st.sets(st.sampled_from(_UPRIGHTS), min_size=1),
)
@settings(max_examples=50, **_HYPOTHESIS_SETTINGS)
def test_orientation_composition_bruteforce(product_allowed, inner_allowed, case_allowed):
    """Spec §4.3: the set of `(inner upright, case upright)` pairs a real
    sweep uses is a subset of the 6x6x6 brute-force oracle's allowed set,
    for a 60x40x30mm product (distinct dims so orientation matters) on a
    small custom 400x300mm pallet (R9, global-constraints.md -- keeps
    every `design_cases_v3` call well under 2s serial; see
    `_small_pallet_fixture`'s docstring for the measured timings) and
    random non-empty allowed-upright sets."""
    from palletopt_solver.innerdesign import design_cases_v3  # noqa: PLC0415 (awaits I5)

    data = _small_pallet_fixture(_base_designed(), (60.0, 40.0, 30.0))
    data["product"]["allowed_upright"] = sorted(product_allowed, key=_UPRIGHTS.index)
    data = _set(data, "inner.allowed_upright", sorted(inner_allowed, key=_UPRIGHTS.index))
    data = _set(data, "case.allowed_upright", sorted(case_allowed, key=_UPRIGHTS.index))
    data = _set(data, "inner.sizing", {"kind": "designed", "units_per_inner": [2]})
    data = _set(data, "sizing", {"kind": "search", "counts": [2]})
    inputs = CaseDesignInputsV3.model_validate(data)

    result = design_cases_v3(inputs)
    allowed_pairs = _brute_three_level_pairs(product_allowed, inner_allowed, case_allowed)
    for candidate in result.candidates:
        assert candidate.inner is not None
        used_pair = (candidate.case_arrangement.inner_axes[2], candidate.pallet.upright)
        assert used_pair in allowed_pairs, (
            f"{candidate.candidate_key}: pair {used_pair!r} not in the brute-force allowed set "
            f"{sorted(allowed_pairs)!r} for product={sorted(product_allowed)!r}, "
            f"inner={sorted(inner_allowed)!r}, case={sorted(case_allowed)!r}"
        )


def test_orientation_composition_bruteforce_equals_on_small_sweep():
    """Spec §4.3, equality case: with every upright allowed everywhere
    (product, inner, case), the brute-force oracle allows all 9
    `(inner upright, case upright)` pairs; a sweep wide enough to realize
    every orientation should use every one of them. Same R9 small-pallet
    fixture as the Hypothesis test above (60x40x30mm product, 400x300mm
    custom pallet); `units_per_inner`/case-count ranges `[2, 4]` measured
    to actually realize all 9 pairs in ~0.4s on this pallet (see
    `_small_pallet_fixture`'s docstring)."""
    from palletopt_solver.innerdesign import design_cases_v3  # noqa: PLC0415 (awaits I5)

    data = _small_pallet_fixture(_base_designed(), (60.0, 40.0, 30.0))
    data["product"]["allowed_upright"] = ["H", "W", "L"]
    data = _set(data, "inner.allowed_upright", ["H", "W", "L"])
    data = _set(data, "case.allowed_upright", ["H", "W", "L"])
    data = _set(data, "inner.sizing", {"kind": "designed", "units_per_inner": [2, 4]})
    data = _set(data, "sizing", {"kind": "search", "counts": [2, 4]})
    inputs = CaseDesignInputsV3.model_validate(data)

    result = design_cases_v3(inputs)
    used_pairs = {
        (c.case_arrangement.inner_axes[2], c.pallet.upright) for c in result.candidates if c.inner is not None
    }
    allowed_pairs = _brute_three_level_pairs({"H", "W", "L"}, {"H", "W", "L"}, {"H", "W", "L"})
    assert used_pairs == allowed_pairs


# ===========================================================================
# Per-unit board weight identity
# ===========================================================================


def test_per_unit_board_identity():
    """Spec §5.3: `board_weight_per_unit_g == paperboard_weight_per_unit_g
    + corrugated_weight_per_unit_g` within 1e-6 for every candidate; on
    the criterion-1 inner in a 4-inner case, paperboard per unit ==
    23.532g (3dp, spec §4.4's worked check: 141.191g / 6 units)."""
    from palletopt_solver.innerdesign import design_cases_v3  # noqa: PLC0415 (awaits I5)

    inputs = CaseDesignInputsV3.model_validate(
        _set(_base_fixed(), "sizing", {"kind": "search", "counts": [4]})
    )
    result = design_cases_v3(inputs)
    assert result.candidates

    for candidate in result.candidates:
        assert _board_weight_identity(
            candidate.board_weight_per_unit_g,
            candidate.paperboard_weight_per_unit_g,
            candidate.corrugated_weight_per_unit_g,
        ), f"{candidate.candidate_key}: board weight identity failed"

    four_inner_candidate = result.candidates[0]
    assert four_inner_candidate.inners_per_case == 4
    assert round(four_inner_candidate.paperboard_weight_per_unit_g, 3) == 23.532
