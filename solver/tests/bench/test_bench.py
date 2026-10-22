"""Benchmarks (spec §1 criterion 4, task 12 brief). Excluded from the
default `pytest` run by the `bench` marker/`addopts` in the repo-root
`pyproject.toml`; run explicitly with `make bench` (`pytest -m bench
solver/tests/bench -s`) to see the timing table.

Each case times `solve()` with all three uprights allowed (`allowed_upright
= ["H", "W", "L"]`), min of 3 timed runs after 1 untimed warm-up run (JIT
of numpy's import machinery, disk caches, etc. should not count against
the budget; the solver itself has no internal caching across calls).
"""

import time

import pytest
from palletopt_solver import Case, Constraints, Inputs, Pallet, solve

# The 8 pallet presets (spec §4.4), copied as plain (length_mm, width_mm,
# height_mm, weight_kg) tuples from api/src/palletopt_api/presets.py so the
# solver test suite never imports from palletopt_api (constraint: solver is
# a pure library). Keep in sync with presets.py if it changes.
PRESETS: list[tuple[str, float, float, float, float]] = [
    ("GMA 48x40 in", 1219.2, 1016, 152.4, 21.8),
    ("EUR 1 (EPAL) 1200x800", 1200, 800, 144, 25.0),
    ("ISO 1200x1000", 1200, 1000, 144, 30.0),
    ("Australian 1165x1165", 1165, 1165, 150, 30.0),
    ("US half 48x20 in", 1219.2, 508, 152.4, 11.0),
    ("US quarter 24x20 in", 609.6, 508, 152.4, 6.0),
    ("EUR 6 half 800x600", 800, 600, 144, 10.0),
    ("Quarter 600x400", 600, 400, 144, 5.0),
]

GMA = PRESETS[0]

# Standard case set (spec §1 criterion 4): every dimension >= 150 mm so
# every upright's footprint qualifies for the fast families.
STANDARD_CASES: list[tuple[float, float, float]] = [
    (400.0, 300.0, 250.0),
    (304.8, 228.6, 152.4),
    (250.0, 200.0, 160.0),
    (600.0, 400.0, 300.0),
    (152.0, 152.0, 152.0),
]

STANDARD_TARGET_S = 1.0
SMALL_TARGET_S = 2.0
PATHOLOGICAL_TARGET_S = 3.0

_WARMUP_RUNS = 1
_TIMED_RUNS = 3


def _inputs(case_dims: tuple[float, float, float], pallet: tuple[str, float, float, float, float]) -> Inputs:
    cl, cw, ch = case_dims
    pname, pl, pw, ph, pweight = pallet
    return Inputs(
        schema_version=1,
        mode="single_sku_case",
        case=Case(length_mm=cl, width_mm=cw, height_mm=ch, weight_kg=10.0, allowed_upright=["H", "W", "L"]),
        pallet=Pallet(name=pname, length_mm=pl, width_mm=pw, height_mm=ph, weight_kg=pweight),
        constraints=Constraints(max_load_height_mm=2500.0, max_gross_weight_kg=5000.0),
    )


def _min_timing(inputs: Inputs) -> float:
    """Min of `_TIMED_RUNS` timed `solve()` calls after `_WARMUP_RUNS`
    untimed warm-up calls."""
    for _ in range(_WARMUP_RUNS):
        solve(inputs)
    best = None
    for _ in range(_TIMED_RUNS):
        t0 = time.perf_counter()
        solve(inputs)
        elapsed = time.perf_counter() - t0
        best = elapsed if best is None else min(best, elapsed)
    assert best is not None
    return best


def _print_row(rows: list[tuple[str, float, float]]) -> None:
    print()
    print(f"{'case':<55}{'time (s)':>12}{'target (s)':>14}")
    for label, elapsed, target in rows:
        mark = "OK" if elapsed <= target else "MISS"
        print(f"{label:<55}{elapsed:>12.4f}{target:>14.2f}  {mark}")


@pytest.mark.bench
def test_bench_standard() -> None:
    rows: list[tuple[str, float, float]] = []
    for pallet in PRESETS:
        for case_dims in STANDARD_CASES:
            label = f"standard {case_dims} on {pallet[0]}"
            elapsed = _min_timing(_inputs(case_dims, pallet))
            rows.append((label, elapsed, STANDARD_TARGET_S))
    _print_row(rows)
    misses = [label for label, elapsed, target in rows if elapsed > target]
    assert not misses, f"standard target ({STANDARD_TARGET_S}s) missed: {misses}"


@pytest.mark.bench
def test_bench_small() -> None:
    elapsed = _min_timing(_inputs((101.0, 76.0, 80.0), GMA))
    _print_row([("small 101x76x80 on GMA 48x40", elapsed, SMALL_TARGET_S)])
    assert elapsed <= SMALL_TARGET_S, f"small target ({SMALL_TARGET_S}s) missed: {elapsed:.4f}s"


@pytest.mark.bench
def test_bench_pathological() -> None:
    # search_complete=false is allowed here (spec §1 criterion 4); only the
    # wall-clock target is asserted.
    elapsed = _min_timing(_inputs((61.0, 41.0, 30.0), GMA))
    _print_row([("pathological 61x41x30 on GMA 48x40", elapsed, PATHOLOGICAL_TARGET_S)])
    assert elapsed <= PATHOLOGICAL_TARGET_S, (
        f"pathological target ({PATHOLOGICAL_TARGET_S}s) missed: {elapsed:.4f}s"
    )


@pytest.mark.bench
def test_bench_elongated() -> None:
    # Worst limit-legal input found by the F-A/F-D sweeps (spec §4.3 problem-size
    # limits): a long, narrow custom pallet whose short axis has very few interior
    # raster points, so the five-block pair loop dominates. Same 3.0 s target as
    # the pathological case.
    inputs = Inputs(
        schema_version=1,
        mode="single_sku_case",
        case=Case(length_mm=20.0, width_mm=190.0, height_mm=10.0, weight_kg=0.01, allowed_upright=["H"]),
        pallet=Pallet(
            name="elongated 12190x200", length_mm=12190.0, width_mm=200.0, height_mm=50.0, weight_kg=5.0
        ),
        constraints=Constraints(max_load_height_mm=200.0, max_gross_weight_kg=50000.0),
    )
    elapsed = _min_timing(inputs)
    _print_row([("elongated 20x190x10 on 12190x200 (H)", elapsed, PATHOLOGICAL_TARGET_S)])
    assert elapsed <= PATHOLOGICAL_TARGET_S, (
        f"elongated target ({PATHOLOGICAL_TARGET_S}s) missed: {elapsed:.4f}s"
    )


@pytest.mark.bench
def test_bench_vectorize_threshold_worst() -> None:
    # Worst limit-legal input found by the second merge-gate review and the
    # controller's sweep: max legal long axis with the short axis's interior
    # raster count at the five-block path threshold (m around 36), whole
    # budget share, guillotine table present. Measured 2.2-2.3 s on the
    # build Mac - this guards the 3.0 s target where its margin is smallest.
    inputs = Inputs(
        schema_version=1,
        mode="single_sku_case",
        case=Case(length_mm=1.0, width_mm=37.0, height_mm=10.0, weight_kg=0.01, allowed_upright=["H"]),
        pallet=Pallet(name="narrow 1219x36", length_mm=1219.0, width_mm=36.0, height_mm=50.0, weight_kg=5.0),
        constraints=Constraints(max_load_height_mm=200.0, max_gross_weight_kg=50000.0),
    )
    elapsed = _min_timing(inputs)
    _print_row([("threshold worst 1x37x10 on 1219x36 (H)", elapsed, PATHOLOGICAL_TARGET_S)])
    assert elapsed <= PATHOLOGICAL_TARGET_S, (
        f"threshold-worst target ({PATHOLOGICAL_TARGET_S}s) missed: {elapsed:.4f}s"
    )
