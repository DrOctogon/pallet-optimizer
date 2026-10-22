import time

from palletopt_solver.exact import exact_layer
from palletopt_solver.fiveblock import five_block
from palletopt_solver.geometry import assert_valid_layout
from palletopt_solver.guillotine import GuillotineTable
from palletopt_solver.raster import raster_points, upper_bound


def test_closes_gap():
    """42x26 / 9x4: heuristic (five-block) scores 29, true optimum is 30.

    The full-assignment hint (AddHint 1 for the 29 hint rects, 0 for every
    other candidate, per the brief) biases this single-worker core search
    away from its fastest path to 30, so a generous deterministic-time
    budget is used here (default 2.0s only suffices for the no-hint path,
    see `test_timing_42x26`).
    """
    Rx, Ry = raster_points(42, 9, 4), raster_points(26, 9, 4)
    hint = five_block(
        42, 26, 9, 4, Rx, Ry, GuillotineTable.build(42, 26, 9, 4), 10**12
    ).optimized
    r = exact_layer(
        42, 26, 9, 4, Rx, Ry, ub=upper_bound(42, 26, 9, 4), hint=hint, deterministic_time=12.0
    )
    assert r.status == "OPTIMAL"
    assert r.count == 30
    assert r.layout is not None
    assert r.layout.family == "optimized"
    assert r.layout.count == 30
    assert_valid_layout(r.layout.rects, 42, 26)


def test_skips_large():
    Rx, Ry = raster_points(1219, 61, 41), raster_points(1016, 61, 41)
    r = exact_layer(1219, 1016, 61, 41, Rx, Ry, ub=upper_bound(1219, 1016, 61, 41), hint=None)
    assert r.status == "SKIPPED_TOO_LARGE"
    assert r.count == 0
    assert r.layout is None


def test_deterministic():
    """Two identical calls (no hint, 5s deterministic budget — enough for
    this instance to reach OPTIMAL, see `test_timing_42x26`) must produce
    the exact same ExactResult."""
    Rx, Ry = raster_points(42, 9, 4), raster_points(26, 9, 4)
    ub = upper_bound(42, 26, 9, 4)
    r1 = exact_layer(42, 26, 9, 4, Rx, Ry, ub=ub, hint=None, deterministic_time=5.0)
    r2 = exact_layer(42, 26, 9, 4, Rx, Ry, ub=ub, hint=None, deterministic_time=5.0)
    assert r1 == r2
    assert r1.status == "OPTIMAL" and r1.count == 30


def test_square():
    Rx, Ry = raster_points(13, 4, 4), raster_points(8, 4, 4)
    r = exact_layer(13, 8, 4, 4, Rx, Ry, ub=upper_bound(13, 8, 4, 4), hint=None)
    assert r.status == "OPTIMAL"
    assert r.count == 6
    assert_valid_layout(r.layout.rects, 13, 8)


def test_ub_caps_objective():
    """Passing a tighter ub than the true optimum (29 < 30) caps the
    objective at ub; a hint matching that exact count lets the solver
    prove it near-instantly."""
    Rx, Ry = raster_points(42, 9, 4), raster_points(26, 9, 4)
    hint = five_block(
        42, 26, 9, 4, Rx, Ry, GuillotineTable.build(42, 26, 9, 4), 10**12
    ).optimized
    r = exact_layer(42, 26, 9, 4, Rx, Ry, ub=29, hint=hint)
    assert r.status == "OPTIMAL"
    assert r.count == 29
    assert_valid_layout(r.layout.rects, 42, 26)


def test_timing_42x26():
    """No hint, 5s deterministic budget: this reaches OPTIMAL in well
    under 5s wall-clock on CI-class hardware (actuals recorded in the
    task report)."""
    Rx, Ry = raster_points(42, 9, 4), raster_points(26, 9, 4)
    t0 = time.perf_counter()
    r = exact_layer(
        42, 26, 9, 4, Rx, Ry, ub=upper_bound(42, 26, 9, 4), hint=None, deterministic_time=5.0
    )
    elapsed = time.perf_counter() - t0
    assert r.status == "OPTIMAL"
    assert r.count == 30
    assert elapsed < 10.0
