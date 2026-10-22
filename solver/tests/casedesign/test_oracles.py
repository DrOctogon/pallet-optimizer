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
  keys those same candidates produce. An explicit example exercises the
  "rounding tie" coincidence category (two genuinely different exact
  inside pairs that round up to the same outside box), alongside the
  random L=2W / L=3W tie categories.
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
    """All `(a, b, c)` with `a*b*c == n`, via a literal triple loop that
    checks the product directly -- no factor is ever derived by
    division (unlike the real implementation's double-loop-plus-division
    shape). The inner ranges are bounded by `n // a` and `n // (a*b)`
    purely to keep this tractable up to n=500; the membership test
    itself is still the plain `a*b*c == n` comparison, not a floor
    division."""
    result: list[tuple[int, int, int]] = []
    for a in range(1, n + 1):
        for b in range(1, n // a + 1):
            for c in range(1, n // (a * b) + 1):
                if a * b * c == n:
                    result.append((a, b, c))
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


def _pareto_axis_deltas(
    a: tuple[int, float, float], b: tuple[int, float, float]
) -> tuple[float, float, float]:
    """Per-axis improvement of `b` over `a`, remapped into a common
    "bigger is better" frame: units and fill are maximize axes already,
    area is negated so every axis points the same direction."""
    units_a, fill_a, area_a = a
    units_b, fill_b, area_b = b
    return (units_b - units_a, fill_b - fill_a, area_a - area_b)


def _brute_dominates(a: tuple[int, float, float], b: tuple[int, float, float]) -> bool:
    """True iff `b` dominates `a`: the three per-axis deltas (all in the
    "bigger is better" frame) are all non-negative and at least one is
    strictly positive. This is read off the min/max of the delta vector
    rather than two separate weak/strict boolean conjunctions over the
    raw tuples -- a different mathematical formulation of the same
    domination rule, so a shared conceptual bug between this oracle and
    the implementation's own comparison is still detectable."""
    deltas = _pareto_axis_deltas(a, b)
    return min(deltas) >= 0 and max(deltas) > 0


def _brute_pareto_flags(points: list[tuple[int, float, float]]) -> list[bool]:
    flags = []
    for i, point in enumerate(points):
        beaten_by_another = any(_brute_dominates(point, other) for j, other in enumerate(points) if j != i)
        flags.append(not beaten_by_another)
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
# Deliberate rounding tie: with rounding_mm=2 and the fixed allowance
# offset (round(2.0*caliper_um)=8000um on x/y), the two factorizations of
# count=6 that assign (nx,ny)=(2,3) and (3,2) to this product give exact
# inside pairs (40074,60159)um and (60111,40106)um -- NOT a permutation of
# each other (40074!=40106, 60159!=60111) -- yet both round up to the
# outside pair {50000,70000}um. This is a coincidence caused by the
# round-up itself, not by the inside dims coinciding, the category the
# brief calls "rounding ties" distinct from the L=2W/L=3W categories below.
@example(dims_mm=(20.037, 20.053, 15.0), count=6, style_key="rsc", rounding_mm=2)
@settings(max_examples=150, **_SETTINGS)
def test_dedup_distinct_boxes_equals_distinct_keys(
    dims_mm: tuple[float, float, float], count: int, style_key: str, rounding_mm: int
) -> None:
    dims_um = (q(dims_mm[0]), q(dims_mm[1]), q(dims_mm[2]))
    rounding_um = q(rounding_mm)

    physical_boxes, keys = _candidates(dims_um, count, style_key, rounding_um)

    assert len(physical_boxes) == len(keys)
