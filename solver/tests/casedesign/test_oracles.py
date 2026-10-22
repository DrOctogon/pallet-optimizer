"""Independent brute-force oracles for the case-design solver (task P5).

Each oracle below is written from the spec and the P2-P4 Interfaces blocks
only (plain loops, no internal helpers from `arrange`/`board`/`metrics`
beyond the public functions under test), then checked with Hypothesis
against the real implementation:

- `ordered_factorizations`: a triple loop over all `(a, b, c)` with
  `a*b*c == n`.
- `fixed_counts`: "increment n until it stops fitting", independently per
  axis, instead of the closed-form division the implementation may use.
- `pareto_flags`: an O(n^2) pairwise domination check.
- dedup: the number of physically distinct outside boxes (by sorted plan
  dims + height) among every arrangement/orientation candidate for a
  product/count/style/board must equal the number of distinct canonical
  keys those same candidates produce.
"""

from hypothesis import example, given, settings
from hypothesis import strategies as st
from palletopt_solver.casedesign.arrange import (
    allowed_case_uprights,
    canonical_key,
    fix_axes,
    fixed_counts,
    inside_for,
    ordered_factorizations,
    product_orientations,
)
from palletopt_solver.casedesign.board import outside_um
from palletopt_solver.casedesign.metrics import pareto_flags
from palletopt_solver.models import Upright
from palletopt_solver.units import q

_SETTINGS = {"deadline": None, "derandomize": True}

# ---------------------------------------------------------------------------
# Factorizations oracle
# ---------------------------------------------------------------------------


def _brute_factorizations(n: int) -> list[tuple[int, int, int]]:
    """All `(a, b, c)` with `a*b*c == n`, via a plain triple loop."""
    result: list[tuple[int, int, int]] = []
    for a in range(1, n + 1):
        if n % a:
            continue
        rest = n // a
        for b in range(1, rest + 1):
            if rest % b:
                continue
            result.append((a, b, rest // b))
    return result


@given(n=st.integers(min_value=1, max_value=500))
@settings(max_examples=150, **_SETTINGS)
def test_ordered_factorizations_matches_brute_force(n: int) -> None:
    oracle = _brute_factorizations(n)
    result = ordered_factorizations(n)

    assert set(result) == set(oracle)
    assert len(result) == len(oracle)
    # Every triple really is a factorization of n.
    for a, b, c in result:
        assert a * b * c == n


# ---------------------------------------------------------------------------
# Fixed counts oracle
# ---------------------------------------------------------------------------


def _brute_axis_count(inside: int, p: int, clearance: int, divider: int, *, has_divider: bool) -> int:
    """Max n by incrementing n until a row of n units (with (n-1) divider
    gaps, when `has_divider`) plus clearance stops fitting in `inside`.
    """
    n = 0
    while True:
        candidate = n + 1
        needed = candidate * p + clearance
        if has_divider:
            needed += (candidate - 1) * divider
        if needed > inside:
            return n
        n = candidate


def _brute_fixed_counts(
    inside_um: tuple[int, int, int],
    p_um: tuple[int, int, int],
    clearance_um: tuple[int, int, int],
    divider_um: int,
) -> tuple[int, int, int]:
    nx = _brute_axis_count(inside_um[0], p_um[0], clearance_um[0], divider_um, has_divider=True)
    ny = _brute_axis_count(inside_um[1], p_um[1], clearance_um[1], divider_um, has_divider=True)
    nz = _brute_axis_count(inside_um[2], p_um[2], clearance_um[2], 0, has_divider=False)
    return (nx, ny, nz)


@given(
    px_mm=st.integers(min_value=1, max_value=400),
    py_mm=st.integers(min_value=1, max_value=400),
    pz_mm=st.integers(min_value=1, max_value=400),
    ix_mm=st.integers(min_value=1, max_value=2000),
    iy_mm=st.integers(min_value=1, max_value=2000),
    iz_mm=st.integers(min_value=1, max_value=2000),
    d_mm=st.integers(min_value=0, max_value=5),
    cx_mm=st.integers(min_value=0, max_value=5),
    cy_mm=st.integers(min_value=0, max_value=5),
    cz_mm=st.integers(min_value=0, max_value=5),
)
# Exact-fit boundary from the P3 brief's review focus 2 (inside exactly
# n*p + (n-1)*d + c): this is the sabotage-sensitive case, guaranteed to be
# exercised rather than left to chance.
@example(px_mm=100, py_mm=1, pz_mm=1, ix_mm=403, iy_mm=1, iz_mm=1, d_mm=2, cx_mm=1, cy_mm=0, cz_mm=0)
@settings(max_examples=200, **_SETTINGS)
def test_fixed_counts_matches_brute_force(
    px_mm: int,
    py_mm: int,
    pz_mm: int,
    ix_mm: int,
    iy_mm: int,
    iz_mm: int,
    d_mm: int,
    cx_mm: int,
    cy_mm: int,
    cz_mm: int,
) -> None:
    p_um = (q(px_mm), q(py_mm), q(pz_mm))
    inside_um = (q(ix_mm), q(iy_mm), q(iz_mm))
    clearance_um = (q(cx_mm), q(cy_mm), q(cz_mm))
    divider_um = q(d_mm)

    oracle = _brute_fixed_counts(inside_um, p_um, clearance_um, divider_um)
    result = fixed_counts(inside_um, p_um, clearance_um, divider_um)

    assert result == oracle
    for n in result:
        assert n >= 0


# ---------------------------------------------------------------------------
# Pareto oracle
# ---------------------------------------------------------------------------


def _brute_dominates(a: tuple[int, float, float], b: tuple[int, float, float]) -> bool:
    """True iff `a` beats `b` on (units up, fill up, area/unit down), with
    at least one strict improvement (equal points never dominate)."""
    units_a, fill_a, area_a = a
    units_b, fill_b, area_b = b
    at_least_as_good = units_a >= units_b and fill_a >= fill_b and area_a <= area_b
    strictly_better = units_a > units_b or fill_a > fill_b or area_a < area_b
    return at_least_as_good and strictly_better


def _brute_pareto_flags(points: list[tuple[int, float, float]]) -> list[bool]:
    flags = []
    for i, point in enumerate(points):
        dominated = any(_brute_dominates(other, point) for j, other in enumerate(points) if j != i)
        flags.append(not dominated)
    return flags


@st.composite
def _pareto_point_lists(draw: st.DrawFn) -> list[tuple[int, float, float]]:
    """A small pool of candidate points, then a list of up to 30 drawn
    (with replacement) from that pool, so ties are common."""
    pool = draw(
        st.lists(
            st.tuples(
                st.integers(min_value=0, max_value=200),
                st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
                st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
            ),
            min_size=1,
            max_size=8,
        )
    )
    indices = draw(st.lists(st.integers(min_value=0, max_value=len(pool) - 1), min_size=0, max_size=30))
    return [pool[i] for i in indices]


@given(points=_pareto_point_lists())
@settings(max_examples=200, **_SETTINGS)
def test_pareto_flags_matches_brute_force(points: list[tuple[int, float, float]]) -> None:
    assert pareto_flags(points) == _brute_pareto_flags(points)


# ---------------------------------------------------------------------------
# Dedup oracle: distinct physical boxes == distinct canonical keys
# ---------------------------------------------------------------------------

_AXIS_OF_ROLE = {"L": 0, "W": 1, "H": 2}
_CALIPER_UM = q(4.0)
_ALLOW = (2.0, 2.0, 4.0)
_BOARD_KEY = "c"
_PRODUCT_ALLOWED: list[Upright] = ["H"]
_CASE_ALLOWED: list[Upright] = ["H"]
_CLEARANCE_UM = (0, 0, 0)
_DIVIDER_UM = 0
_DIVIDERS_ON = False


def _footprint_for(dims_um: tuple[int, int, int], orientation: tuple[str, str, str]) -> tuple[int, int, int]:
    """Product dims on each case axis for `orientation` (role letters index
    into (length, width, height))."""
    a, b, c = (dims_um[_AXIS_OF_ROLE[role]] for role in orientation)
    return (a, b, c)


def _candidates(
    dims_um: tuple[int, int, int], count: int, style_key: str, rounding_um: int
) -> tuple[set[tuple[tuple[int, int], int]], set[str]]:
    """Every (orientation, arrangement) candidate laying out `count` units
    of `dims_um`, split into its physical outside-box identity (sorted plan
    dims + height) and its canonical key."""
    physical_boxes: set[tuple[tuple[int, int], int]] = set()
    keys: set[str] = set()

    for orientation in product_orientations(dims_um, _PRODUCT_ALLOWED):
        p_axes = _footprint_for(dims_um, orientation)
        for arr in ordered_factorizations(count):
            inside = inside_for(arr, p_axes, _CLEARANCE_UM, _DIVIDER_UM)
            _, fixed_orientation, fixed_inside = fix_axes(arr, orientation, inside)
            outside = outside_um(fixed_inside, _ALLOW, _CALIPER_UM, rounding_um)
            uprights = allowed_case_uprights(fixed_orientation, _PRODUCT_ALLOWED, _CASE_ALLOWED)
            key = canonical_key(
                style_key,
                _BOARD_KEY,
                _CALIPER_UM,
                _ALLOW,
                _DIVIDERS_ON,
                _DIVIDER_UM,
                outside,
                count,
                uprights,
            )
            plan_a, plan_b = sorted((outside[0], outside[1]))
            physical_boxes.add(((plan_a, plan_b), outside[2]))
            keys.add(key)

    return physical_boxes, keys


@st.composite
def _dedup_products(draw: st.DrawFn) -> tuple[float, float, float]:
    """Products deliberately including L = 2W, L = 3W and plain random
    ties, per the brief."""
    length_mm = draw(st.integers(min_value=30, max_value=400))
    tie = draw(st.sampled_from(["half", "third", "random"]))
    if tie == "half":
        width_mm: float = length_mm / 2
    elif tie == "third":
        width_mm = length_mm / 3
    else:
        width_mm = draw(st.floats(min_value=10, max_value=length_mm, allow_nan=False))
    height_mm = draw(st.floats(min_value=10, max_value=250, allow_nan=False))
    return (length_mm, width_mm, height_mm)


@given(
    dims_mm=_dedup_products(),
    count=st.integers(min_value=1, max_value=24),
    style_key=st.sampled_from(["rsc", "fol"]),
    rounding_mm=st.sampled_from([0, 1, 2]),
)
@settings(max_examples=150, **_SETTINGS)
def test_dedup_distinct_boxes_equals_distinct_keys(
    dims_mm: tuple[float, float, float], count: int, style_key: str, rounding_mm: int
) -> None:
    dims_um = (q(dims_mm[0]), q(dims_mm[1]), q(dims_mm[2]))
    rounding_um = q(rounding_mm)

    physical_boxes, keys = _candidates(dims_um, count, style_key, rounding_um)

    assert len(physical_boxes) == len(keys)
