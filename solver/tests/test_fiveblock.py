import time

import pytest
from palletopt_solver.fiveblock import five_block
from palletopt_solver.geometry import assert_valid_layout
from palletopt_solver.guillotine import GuillotineTable
from palletopt_solver.raster import raster_points


def run(L, W, a, b, budget=10**12, with_table=True):
    Rx, Ry = raster_points(L, a, b), raster_points(W, a, b)
    return five_block(
        L, W, a, b, Rx, Ry, GuillotineTable.build(L, W, a, b) if with_table else None, budget
    )


def test_classic_pinwheel():
    r = run(3, 3, 2, 1)
    assert r.pinwheel.count == 4 and r.complete  # 4 around an empty centre; column gets 3


@pytest.mark.parametrize(
    "L,W,a,b,v",
    [
        (41, 41, 13, 7, 18),
        (45, 34, 12, 3, 41),
        (41, 31, 13, 3, 32),
        (42, 26, 9, 4, 29),
    ],
)
def test_optimized_counts(L, W, a, b, v):
    r = run(L, W, a, b)
    assert r.optimized.count == v
    assert_valid_layout(r.optimized.rects, L, W)


def test_square_footprint_too_few_points():
    r = run(13, 8, 4, 4)
    assert r.pinwheel is None and r.optimized is None and r.complete and r.cells_evaluated == 0


def test_budget_stops():
    r = run(1219, 1016, 61, 41, budget=1000)
    assert r.complete is False and r.cells_evaluated <= 1000


def test_no_table_no_optimized():
    assert run(41, 41, 13, 7, with_table=False).optimized is None


def test_layouts_valid():
    r = run(48, 40, 16, 12)
    assert_valid_layout(r.pinwheel.rects, 48, 40)


def test_no_regression_vs_guillotine():
    """Five-block on the 1219x1016/101x76 instance (guillotine alone
    scores 160, spec §5.5 table) must finish fast and never score below
    guillotine's own optimum."""
    t0 = time.perf_counter()
    r = run(1219, 1016, 101, 76)
    elapsed = time.perf_counter() - t0
    assert elapsed < 3.0
    assert r.optimized is None or r.optimized.count >= 160
