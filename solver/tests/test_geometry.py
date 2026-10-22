from dataclasses import FrozenInstanceError

import pytest
from palletopt_solver.geometry import (
    Layout,
    assert_valid_layout,
    bbox,
    homogeneous_rects,
    overlap_area,
    rects_overlap,
)


def test_homogeneous_rects_tie_breaks_a_along_x():
    rs = homogeneous_rects(24, 24, 12, 6)
    assert len(rs) == 8
    assert all(r[2] == 12 for r in rs)


def test_homogeneous_rects_with_offset():
    rs = homogeneous_rects(48, 40, 16, 12, ox=5, oy=7)
    assert len(rs) == 9
    assert min(r[0] for r in rs) == 5
    assert_valid_layout(rs, 53, 47)


def test_homogeneous_rects_row_major_order():
    rs = homogeneous_rects(24, 24, 12, 6)
    # a along x on tie -> dx=12, dy=6; row-major x then y.
    assert rs[0] == (0, 0, 12, 6)
    assert rs[1] == (0, 6, 12, 6)


def test_homogeneous_rects_entries_are_python_ints():
    rs = homogeneous_rects(48, 40, 16, 12, ox=5, oy=7)
    for r in rs:
        for v in r:
            assert isinstance(v, int)


def test_rects_overlap_positive_area():
    assert rects_overlap((0, 0, 2, 2), (1, 1, 2, 2))
    assert not rects_overlap((0, 0, 2, 2), (2, 0, 2, 2))  # edge touch, no area
    assert not rects_overlap((0, 0, 2, 2), (3, 3, 2, 2))


def test_overlap_area():
    assert overlap_area((0, 0, 2, 2), (1, 1, 2, 2)) == 1
    assert overlap_area((0, 0, 2, 2), (2, 0, 2, 2)) == 0
    assert overlap_area((0, 0, 2, 2), (0, 0, 2, 2)) == 4


def test_assert_valid_layout_passes():
    rs = homogeneous_rects(48, 40, 16, 12, ox=5, oy=7)
    assert_valid_layout(rs, 53, 47)


def test_assert_valid_layout_raises_on_overlap():
    with pytest.raises(AssertionError):
        assert_valid_layout([(0, 0, 2, 2), (1, 1, 2, 2)], 10, 10)


def test_assert_valid_layout_raises_on_out_of_bounds():
    with pytest.raises(AssertionError):
        assert_valid_layout([(0, 0, 5, 5)], 4, 10)
    with pytest.raises(AssertionError):
        assert_valid_layout([(-1, 0, 2, 2)], 10, 10)


def test_layout_count_is_property():
    layout = Layout("column", ((5, 5, 2, 1), (7, 5, 2, 1)))
    assert layout.count == 2
    assert isinstance(type(layout).count, property)


def test_layout_bbox_and_normalized():
    layout = Layout("column", ((5, 5, 2, 1), (7, 5, 2, 1)))
    assert layout.normalized() == ((0, 0, 2, 1), (2, 0, 2, 1))
    assert layout.bbox() == (5, 5, 9, 6)


def test_bbox_matches_layout_bbox():
    rects = ((5, 5, 2, 1), (7, 5, 2, 1))
    assert bbox(rects) == Layout("column", rects).bbox() == (5, 5, 9, 6)


def test_bbox_raises_on_empty():
    with pytest.raises(ValueError):
        bbox(())


def test_layout_normalized_sorts_lexicographically():
    layout = Layout(
        "column",
        ((2, 0, 1, 1), (0, 1, 1, 1), (0, 0, 1, 1)),
    )
    assert layout.normalized() == ((0, 0, 1, 1), (0, 1, 1, 1), (2, 0, 1, 1))


def test_layout_translated():
    layout = Layout("column", ((5, 5, 2, 1),))
    moved = layout.translated(3, -2)
    assert moved.rects == ((8, 3, 2, 1),)
    assert moved.family == "column"


def test_layout_is_frozen():
    layout = Layout("column", ((0, 0, 1, 1),))
    with pytest.raises(FrozenInstanceError):
        layout.family = "two_block"  # type: ignore[misc]
