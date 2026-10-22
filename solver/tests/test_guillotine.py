import time

import pytest
from palletopt_solver.geometry import assert_valid_layout
from palletopt_solver.guillotine import GuillotineTable


@pytest.mark.parametrize(
    "L,W,a,b,v",
    [
        (48, 40, 16, 12, 10),
        (1200, 1000, 250, 160, 28),
        (1219, 1016, 152, 102, 77),
        (41, 41, 13, 7, 17),
        (42, 26, 9, 4, 28),
        (45, 34, 12, 3, 39),
        (41, 31, 13, 3, 31),
        (3, 3, 2, 1, 4),
        (13, 8, 4, 4, 6),
    ],
)
def test_value(L, W, a, b, v):
    t = GuillotineTable.build(L, W, a, b)
    assert t.best() == v
    rs = t.rects(L, W)
    assert len(rs) == v
    assert_valid_layout(rs, L, W)


def test_value_at_non_raster_size():
    t = GuillotineTable.build(48, 40, 16, 12)
    assert t.value(47, 40) == t.value(44, 40)  # 44 = largest raster <= 47


def test_rects_offset():
    rs = GuillotineTable.build(48, 40, 16, 12).rects(48, 40, ox=100, oy=200)
    assert min(r[0] for r in rs) == 100


def test_deterministic():
    assert GuillotineTable.build(42, 26, 9, 4).rects(42, 26) == GuillotineTable.build(42, 26, 9, 4).rects(
        42, 26
    )


def test_large_grid_performance():
    t0 = time.perf_counter()
    table = GuillotineTable.build(1219, 1016, 101, 76)
    assert table.best() == 160
    assert time.perf_counter() - t0 < 2.0


def test_build_speed_pathological():
    # 320x225 raster grid (72,000 cells) -- the horizontal pass used to
    # rebuild its candidate/partner index lists from scratch on every (i, j)
    # pair; vectorizing that (see guillotine.py's CS/DS precompute) brought
    # this from ~5.6s to well under the 1.0s goal. 1.5s leaves margin.
    t0 = time.perf_counter()
    table = GuillotineTable.build(1219, 1016, 61, 41)
    elapsed = time.perf_counter() - t0
    assert table.best() == 481
    assert elapsed < 1.5
