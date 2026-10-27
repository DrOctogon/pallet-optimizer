"""Tests for the mixed-pallet internal geometry dataclasses (task C1)."""

import dataclasses

import pytest
from palletopt_solver.mixed.geom import Item, Placed, Rect


def test_rect_area():
    assert Rect(x=0, y=0, dx=10, dy=5).area() == 50


def test_rect_overlap_disjoint():
    a = Rect(x=0, y=0, dx=10, dy=10)
    b = Rect(x=20, y=20, dx=10, dy=10)
    assert a.overlap(b) == 0
    assert b.overlap(a) == 0


def test_rect_overlap_edge_touching_is_zero():
    """Two rects sharing only an edge (zero-width intersection) overlap 0,
    not a positive sliver — they are not resting on each other."""
    a = Rect(x=0, y=0, dx=10, dy=10)
    b = Rect(x=10, y=0, dx=10, dy=10)  # shares the x=10 edge
    assert a.overlap(b) == 0
    assert b.overlap(a) == 0

    c = Rect(x=0, y=10, dx=10, dy=10)  # shares the y=10 edge
    assert a.overlap(c) == 0


def test_rect_overlap_contained():
    outer = Rect(x=0, y=0, dx=20, dy=20)
    inner = Rect(x=5, y=5, dx=10, dy=10)
    assert outer.overlap(inner) == 100
    assert inner.overlap(outer) == 100


def test_rect_overlap_partial():
    a = Rect(x=0, y=0, dx=10, dy=10)
    b = Rect(x=5, y=5, dx=10, dy=10)
    # overlap is the 5x5 corner square
    assert a.overlap(b) == 25
    assert b.overlap(a) == 25


def _item(key, dz, weight=1000, dx=100, dy=100, sku_index=0, top_only=False):
    return Item(key=key, sku_index=sku_index, dx=dx, dy=dy, dz=dz, weight=weight, top_only=top_only)


def test_layerplan_weight_and_footprint_area():
    from palletopt_solver.mixed.geom import LayerPlan

    tall = _item(key=1, dz=250, weight=5000, dx=100, dy=200)
    short = _item(key=2, dz=250, weight=3000, dx=50, dy=50)
    layer = LayerPlan(
        kind="mixed",
        height=250,
        placements=(
            Placed(item=tall, rect=Rect(x=0, y=0, dx=100, dy=200)),
            Placed(item=short, rect=Rect(x=100, y=0, dx=50, dy=50)),
        ),
    )
    assert layer.weight() == 8000
    assert layer.footprint_area() == 100 * 200 + 50 * 50


def test_layerplan_flush_excludes_a_15pct_shorter_case():
    from palletopt_solver.mixed.geom import LayerPlan

    full_height = 250
    short_height = 213  # ~15% shorter than 250, as the brief's example
    flush = _item(key=1, dz=full_height, weight=5000)
    short = _item(key=2, dz=short_height, weight=3000)
    layer = LayerPlan(
        kind="mixed",
        height=full_height,
        placements=(
            Placed(item=flush, rect=Rect(x=0, y=0, dx=100, dy=100)),
            Placed(item=short, rect=Rect(x=100, y=0, dx=100, dy=100)),
        ),
    )
    flush_placements = layer.flush()
    assert [p.item.key for p in flush_placements] == [1]


def test_frozen_and_slotted():
    """Interfaces doc: frozen, slotted dataclasses (no pydantic on the hot
    path) — mutating a field fails, and there is no `__dict__` to stash
    arbitrary attributes in."""
    rect = Rect(x=0, y=0, dx=1, dy=1)
    assert dataclasses.is_dataclass(rect)
    with pytest.raises(dataclasses.FrozenInstanceError):
        rect.x = 5
    assert not hasattr(rect, "__dict__")
