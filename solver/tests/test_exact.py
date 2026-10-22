import json
import time
from pathlib import Path

import pytest
from palletopt_solver.exact import exact_layer
from palletopt_solver.fiveblock import five_block
from palletopt_solver.geometry import assert_valid_layout
from palletopt_solver.guillotine import GuillotineTable
from palletopt_solver.raster import raster_points, upper_bound

ORACLE_FIXTURE = Path(__file__).parent / "fixtures" / "oracle_instances.json"


def test_closes_gap_with_hint():
    """42x26 / 9x4: heuristic (five-block) scores 29, true optimum is 30.

    Raster-cell coverage model (spec §5.3, amended) reaches OPTIMAL 30
    within the *default* deterministic_time (2.0s) even with the
    five-block hint biasing the search.
    """
    Rx, Ry = raster_points(42, 9, 4), raster_points(26, 9, 4)
    hint = five_block(
        42, 26, 9, 4, Rx, Ry, GuillotineTable.build(42, 26, 9, 4), 10**12
    ).optimized
    r = exact_layer(42, 26, 9, 4, Rx, Ry, ub=upper_bound(42, 26, 9, 4), hint=hint)
    assert r.status == "OPTIMAL"
    assert r.count == 30
    assert r.layout is not None
    assert r.layout.family == "optimized"
    assert r.layout.count == 30
    assert_valid_layout(r.layout.rects, 42, 26)


def test_closes_gap_without_hint():
    """Same instance, no hint, default deterministic_time."""
    Rx, Ry = raster_points(42, 9, 4), raster_points(26, 9, 4)
    r = exact_layer(42, 26, 9, 4, Rx, Ry, ub=upper_bound(42, 26, 9, 4), hint=None)
    assert r.status == "OPTIMAL"
    assert r.count == 30
    assert r.layout is not None
    assert_valid_layout(r.layout.rects, 42, 26)


def test_skips_large():
    Rx, Ry = raster_points(1219, 61, 41), raster_points(1016, 61, 41)
    r = exact_layer(1219, 1016, 61, 41, Rx, Ry, ub=upper_bound(1219, 1016, 61, 41), hint=None)
    assert r.status == "SKIPPED_TOO_LARGE"
    assert r.count == 0
    assert r.layout is None


def test_deterministic():
    """Two identical calls (no hint, default deterministic_time) must
    produce the exact same ExactResult."""
    Rx, Ry = raster_points(42, 9, 4), raster_points(26, 9, 4)
    ub = upper_bound(42, 26, 9, 4)
    r1 = exact_layer(42, 26, 9, 4, Rx, Ry, ub=ub, hint=None)
    r2 = exact_layer(42, 26, 9, 4, Rx, Ry, ub=ub, hint=None)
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


def test_timing_heuristic_already_optimal():
    """1200x1000 / 250x160: the heuristic's best count (28) is already the
    true optimum; the exact phase must prove this well under 1.0s
    wall-clock with the default deterministic_time budget (the
    AddNoOverlap2D model burned ~3s wall and stayed stuck at FEASIBLE 29
    on the 42x26 case, which drove this amendment)."""
    Rx, Ry = raster_points(1200, 250, 160), raster_points(1000, 250, 160)
    t0 = time.perf_counter()
    r = exact_layer(
        1200, 1000, 250, 160, Rx, Ry, ub=upper_bound(1200, 1000, 250, 160), hint=None
    )
    elapsed = time.perf_counter() - t0
    assert r.status == "OPTIMAL"
    assert r.count == 28
    assert elapsed < 1.0


_ORACLE_INSTANCES = json.loads(ORACLE_FIXTURE.read_text())["instances"]


@pytest.mark.parametrize(
    "instance",
    _ORACLE_INSTANCES,
    ids=[f"{i['L']}x{i['W']}_{i['a']}x{i['b']}" for i in _ORACLE_INSTANCES],
)
def test_oracle_fixture(instance):
    """Every oracle instance (unit-cell CP-SAT ground truth) must be
    reproduced exactly by the raster-cell coverage model at OPTIMAL."""
    L, W, a, b, optimum = (
        instance["L"],
        instance["W"],
        instance["a"],
        instance["b"],
        instance["optimum"],
    )
    Rx, Ry = raster_points(L, a, b), raster_points(W, a, b)
    r = exact_layer(L, W, a, b, Rx, Ry, ub=upper_bound(L, W, a, b), hint=None)
    assert r.status == "OPTIMAL"
    assert r.count == optimum
