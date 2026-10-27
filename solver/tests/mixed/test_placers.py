"""Tests for the mixed-pallet placers (task S1): extreme point and
max-rects best-short-side-fit. Spec §5.2.
"""

import itertools
import random

import pytest
from palletopt_solver.mixed.geom import Item, Rect
from palletopt_solver.mixed.placers import (
    PLACERS,
    _contains,
    _orientations,
    _split_free_rect,
    _update_free_rects,
)

GMA_DECK_L = 1_219_200  # 1219.2 mm in micrometres
GMA_DECK_W = 1_016_000  # 1016 mm


def _item(key, dx, dy, *, sku_index=0, dz=250_000, weight=10_000_000, top_only=False):
    return Item(key=key, sku_index=sku_index, dx=dx, dy=dy, dz=dz, weight=weight, top_only=top_only)


def _assert_no_overlap_and_in_deck(deck_l, deck_w, placed):
    rects = [p.rect for p in placed]
    for r in rects:
        assert r.x >= 0 and r.y >= 0
        assert r.x + r.dx <= deck_l
        assert r.y + r.dy <= deck_w
    for a, b in itertools.combinations(rects, 2):
        assert a.overlap(b) == 0, f"{a} overlaps {b}"


def _random_items(rng, count):
    items = []
    for key in range(count):
        dx = rng.randint(40_000, 350_000)
        dy = rng.randint(40_000, 350_000)
        items.append(
            _item(
                key,
                dx,
                dy,
                sku_index=rng.randint(0, 3),
                dz=rng.randint(50_000, 300_000),
                weight=rng.randint(100, 50_000),
                top_only=rng.choice([True, False]),
            )
        )
    return items


@pytest.mark.parametrize("placer_name", list(PLACERS))
def test_no_overlap_and_in_deck_on_500_seeded_item_lists(placer_name):
    """Overlap is checked with `Rect.overlap`, never trusted, over 500
    seeded random item lists."""
    placer = PLACERS[placer_name]
    for seed in range(500):
        rng = random.Random(seed)
        items = _random_items(rng, rng.randint(5, 25))
        placed, unplaced = placer(GMA_DECK_L, GMA_DECK_W, items)

        _assert_no_overlap_and_in_deck(GMA_DECK_L, GMA_DECK_W, placed)

        placed_keys = {p.item.key for p in placed}
        unplaced_keys = {i.key for i in unplaced}
        assert placed_keys.isdisjoint(unplaced_keys)
        assert placed_keys | unplaced_keys == {i.key for i in items}
        assert len(placed_keys) == len(placed)  # no duplicates emitted


@pytest.mark.parametrize("placer_name", list(PLACERS))
def test_criterion_3_eight_cases_fit_one_layer(placer_name):
    """Criterion 3: SKU X qty 4 and SKU Y qty 4, both 400 x 300 mm,
    fit in a single layer with either placer."""
    placer = PLACERS[placer_name]
    items = [_item(k, 400_000, 300_000, sku_index=0, weight=10_000_000) for k in range(4)]
    items += [_item(k, 400_000, 300_000, sku_index=1, weight=8_000_000) for k in range(4, 8)]

    placed, unplaced = placer(GMA_DECK_L, GMA_DECK_W, items)

    assert unplaced == []
    assert len(placed) == 8
    _assert_no_overlap_and_in_deck(GMA_DECK_L, GMA_DECK_W, placed)


@pytest.mark.parametrize("placer_name", list(PLACERS))
def test_rotation_used_only_when_needed(placer_name):
    """An item that only fits rotated is placed rotated; an item that
    fits unrotated is never gratuitously rotated."""
    placer = PLACERS[placer_name]

    # Fits only when rotated: 100 x 50 in a 60 x 100 deck.
    needs_rotation = [_item(0, 100, 50)]
    placed, unplaced = placer(60, 100, needs_rotation)
    assert unplaced == []
    assert (placed[0].rect.dx, placed[0].rect.dy) == (50, 100)

    # Fits unrotated trivially: must not be swapped even though the
    # rotated orientation would also fit.
    fits_unrotated = [_item(0, 40, 30)]
    placed, unplaced = placer(100, 100, fits_unrotated)
    assert unplaced == []
    assert (placed[0].rect.dx, placed[0].rect.dy) == (40, 30)


def test_square_items_never_duplicated_as_rotated_candidates():
    square = _item(0, 100, 100)
    assert _orientations(square) == [(100, 100)]

    non_square = _item(1, 100, 50)
    assert _orientations(non_square) == [(100, 50), (50, 100)]


@pytest.mark.parametrize("placer_name", list(PLACERS))
def test_emission_order_equals_placement_order(placer_name):
    """`placed` lists items in the order they were placed, i.e. the
    input order restricted to the items that fit — never re-sorted
    geometrically."""
    placer = PLACERS[placer_name]
    items = [
        _item(0, 60, 60),
        _item(1, 200, 10),  # too big in either rotation on a 100x100 deck
        _item(2, 30, 30),
        _item(3, 500, 500),  # too big
        _item(4, 10, 10),
    ]
    placed, unplaced = placer(100, 100, items)

    placed_keys = [p.item.key for p in placed]
    assert placed_keys == sorted(placed_keys)
    assert {1, 3}.issubset({i.key for i in unplaced})
    _assert_no_overlap_and_in_deck(100, 100, placed)


# --- max-rects split regression (spec §5.2, "the spike's split-formula bug") ---


def test_split_regression_placement_spanning_two_free_rects_splits_both():
    """A placement whose footprint overlaps two separate free rects
    must split both of them; leaving one untouched is the named bug."""
    free_rects = [
        Rect(x=0, y=0, dx=500, dy=1000),
        Rect(x=500, y=0, dx=500, dy=1000),
    ]
    placed = Rect(x=400, y=200, dx=200, dy=300)

    updated = _update_free_rects(free_rects, placed)

    # Neither original free rect survives unmodified: both overlapped
    # the placement and had to be split.
    assert Rect(x=0, y=0, dx=500, dy=1000) not in updated
    assert Rect(x=500, y=0, dx=500, dy=1000) not in updated
    # Pieces from both sides are present.
    assert Rect(x=0, y=0, dx=400, dy=1000) in updated
    assert Rect(x=600, y=0, dx=400, dy=1000) in updated
    for rect in updated:
        assert rect.overlap(placed) == 0


def test_split_regression_fully_contained_rect_after_split_is_pruned():
    """A free rect that becomes a strict subset of another after a
    split must be pruned, not left as a redundant duplicate."""
    free_rects = [
        Rect(x=0, y=0, dx=1000, dy=1000),
        Rect(x=0, y=0, dx=1000, dy=500),
    ]
    placed = Rect(x=800, y=0, dx=200, dy=500)

    updated = _update_free_rects(free_rects, placed)

    assert set(updated) == {
        Rect(x=0, y=0, dx=800, dy=1000),
        Rect(x=0, y=500, dx=1000, dy=500),
    }
    for rect in updated:
        assert rect.overlap(placed) == 0


def test_split_free_rect_formula():
    free = Rect(x=0, y=0, dx=500, dy=1000)
    placed = Rect(x=400, y=200, dx=200, dy=300)
    pieces = _split_free_rect(free, placed)
    assert set(pieces) == {
        Rect(x=0, y=0, dx=400, dy=1000),
        Rect(x=0, y=0, dx=500, dy=200),
        Rect(x=0, y=500, dx=500, dy=500),
    }


def test_contains():
    outer = Rect(x=0, y=0, dx=800, dy=1000)
    inner = Rect(x=0, y=0, dx=800, dy=500)
    assert _contains(outer, inner)
    assert not _contains(inner, outer)
    disjoint = Rect(x=800, y=0, dx=200, dy=500)
    assert not _contains(outer, disjoint)
