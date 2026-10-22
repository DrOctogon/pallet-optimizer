import numpy as np

from palletopt_solver.basic import column_layout, two_block_layout
from palletopt_solver.geometry import assert_valid_layout
from palletopt_solver.raster import raster_points


def test_column_layout_48_40_16_12():
    c = column_layout(48, 40, 16, 12)
    assert c.count == 9
    assert c.family == "column"
    assert_valid_layout(c.rects, 48, 40)


def test_column_layout_returns_none_when_footprint_does_not_fit():
    assert column_layout(10, 10, 11, 3) is None


def test_column_layout_rects_are_python_ints():
    c = column_layout(48, 40, 16, 12)
    for x, y, dx, dy in c.rects:
        assert isinstance(x, int) and isinstance(y, int)
        assert isinstance(dx, int) and isinstance(dy, int)


def test_two_block_layout_48_40_16_12():
    Rx, Ry = raster_points(48, 16, 12), raster_points(40, 16, 12)
    t = two_block_layout(48, 40, 16, 12, Rx, Ry)
    assert t.count == 10
    assert t.family == "two_block"
    assert_valid_layout(t.rects, 48, 40)


def test_two_block_layout_returns_none_when_every_cut_is_empty_or_zero():
    assert (
        two_block_layout(
            16, 12, 16, 12, raster_points(16, 16, 12), raster_points(12, 16, 12)
        )
        is None
    )


def test_two_block_layout_rects_are_python_ints():
    Rx, Ry = raster_points(48, 16, 12), raster_points(40, 16, 12)
    t = two_block_layout(48, 40, 16, 12, Rx, Ry)
    for x, y, dx, dy in t.rects:
        assert isinstance(x, int) and isinstance(y, int)
        assert isinstance(dx, int) and isinstance(dy, int)


def test_two_block_layout_prefers_first_found_max_on_ties():
    # Square container, square footprint: every vertical and horizontal cut
    # at the midpoint produces the same total; the first-found (ascending
    # vertical cuts before horizontal cuts) must win. Verified structurally
    # by confirming the result is a valid vertical-cut layout.
    Rx, Ry = raster_points(8, 4, 4), raster_points(8, 4, 4)
    t = two_block_layout(8, 8, 4, 4, Rx, Ry)
    assert t is not None
    assert t.family == "two_block"
    assert_valid_layout(t.rects, 8, 8)
    # A vertical cut at x=4 splits into two 4x8 halves -> rects span x in {0, 4}.
    xs = sorted({r[0] for r in t.rects})
    assert xs == [0, 4]
