"""Tests for layer construction (task S4): full/partial layers, height
bands, mixed-layer packing (C6 centring). Spec: §5.1 steps 3-5, §5.3,
§5.4, C6; criteria 1-2.
"""

import pytest
from palletopt_solver.mixed import skulayer
from palletopt_solver.mixed.geom import Budget, Item, LayerPlan, Placed, Rect, SkuLayer
from palletopt_solver.mixed.layers import centre, full_layer, height_bands, pack_bands, partial_layer
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.models import Pallet

GMA_PALLET = Pallet(name="GMA 48x40 in", length_mm=1219.2, width_mm=1016.0, height_mm=150.0, weight_kg=25.0)
DECK_L = 1_219_200
DECK_W = 1_016_000


def _budget(payload=1_475_000_000, usable_h=1_374_000, crush_limit=(None,) * 4):
    return Budget(
        deck_l=DECK_L,
        deck_w=DECK_W,
        usable_h=usable_h,
        payload=payload,
        min_support_ppm=750_000,
        crush_limit=crush_limit,
    )


def _sku(sku_id, length_mm, width_mm, height_mm, weight_kg, qty, **kw):
    return MixedSku(
        sku_id=sku_id,
        length_mm=length_mm,
        width_mm=width_mm,
        height_mm=height_mm,
        weight_kg=weight_kg,
        qty=qty,
        **kw,
    )


def _harvest(skus):
    inputs = MixedPalletInputs(
        schema_version=4,
        mode="mixed_pallet",
        skus=skus,
        pallet=GMA_PALLET,
        constraints=MixedConstraints(max_load_height_mm=1524.0, max_gross_weight_kg=1500.0),
    )
    outcomes, degraded = skulayer.classify_and_harvest(inputs)
    assert degraded is False
    return outcomes


def _sku_a_layer() -> SkuLayer:
    """Criterion 1/2's SKU A: 400x300x250mm, 12kg, upright H. qty here
    only needs to be big enough to get one full layer (n=10); the real
    harvested `layer_a` rects are what matter for this module."""
    outcome = _harvest([_sku("A", 400.0, 300.0, 250.0, 12.0, 60)])[0]
    assert isinstance(outcome, SkuLayer)
    return outcome


# --------------------------------------------------------------------------
# full_layer
# --------------------------------------------------------------------------


def test_full_layer_matches_harvested_rects_exactly():
    sku = _sku_a_layer()
    layer = full_layer(sku, DECK_L, DECK_W)
    assert layer.kind == "full"
    assert layer.height == sku.dz
    assert len(layer.placements) == sku.n == 10
    assert [p.rect for p in layer.placements] == list(sku.rects)
    for i, placed in enumerate(layer.placements):
        assert placed.item.key == i
        assert placed.item.sku_index == sku.sku_index
        assert placed.item.dz == sku.dz
        assert placed.item.weight == sku.weight
        assert placed.item.top_only is False
        assert (placed.item.dx, placed.item.dy) == (placed.rect.dx, placed.rect.dy)


# --------------------------------------------------------------------------
# partial_layer -- criterion 2's exact tie-break regression
# --------------------------------------------------------------------------


def test_criterion_2_partial_layer_picks_exact_5_rects_with_tie_break():
    """Criterion 2: SKU A qty 55 -> remainder of 5 cases, the 5 placements
    of the full layer nearest the deck centre. The real 5th/6th-nearest
    cases tie exactly at centre-distance^2 162,500 mm^2, both at
    y = 408 mm (x = 9.6 vs x = 809.6 mm); the compound key (dist2, y, x)
    must pick x = 9.6, never x = 809.6 (computed independently against the
    real harvested rects below, not by re-deriving the production formula)."""
    sku = _sku_a_layer()
    layer = partial_layer(sku, 5, DECK_L, DECK_W)

    assert layer.kind == "partial"
    assert layer.height == sku.dz
    assert len(layer.placements) == 5

    got_rects = {(p.rect.x, p.rect.y, p.rect.dx, p.rect.dy) for p in layer.placements}
    expected_rects = {
        (409_600, 408_000, 400_000, 300_000),  # nearest, dist2 scaled 0
        (309_600, 8_000, 300_000, 400_000),
        (609_600, 8_000, 300_000, 400_000),
        (409_600, 708_000, 400_000, 300_000),
        (9_600, 408_000, 400_000, 300_000),  # the tie winner: x = 9.6 mm
    }
    assert got_rects == expected_rects
    # The tie loser (x = 809.6 mm, same y = 408 mm) must not appear.
    assert (809_600, 408_000, 400_000, 300_000) not in got_rects

    for placed in layer.placements:
        assert placed.item.sku_index == sku.sku_index
        assert placed.item.dz == sku.dz
        assert placed.item.weight == sku.weight


def test_partial_layer_is_subset_of_full_layer_rects():
    """Support of a partial layer on the same SKU's full layer is 100%
    by construction (§5.4): every partial rect must come from the full
    layer's own rect set, never a fabricated one."""
    sku = _sku_a_layer()
    layer = partial_layer(sku, 3, DECK_L, DECK_W)
    full_rects = set(sku.rects)
    assert all(p.rect in full_rects for p in layer.placements)


def test_partial_layer_tie_break_prefers_lower_x_not_input_order():
    """Dependency-free regression for the compound key `(dist2, y, x)`:
    two rects tie exactly on distance^2 and y, differing only in x. The
    higher-x one is listed FIRST in `rects` -- a naive `sorted(key=dist)`
    (no tie-break) would stably keep that wrong, input-order choice; the
    compound key must still pick the lower-x rect."""
    # listed first, wrong pick without the tie-break
    higher_x = Rect(x=550_000, y=450_000, dx=100_000, dy=100_000)
    lower_x = Rect(x=350_000, y=450_000, dx=100_000, dy=100_000)  # correct pick
    sku = SkuLayer(
        sku_index=0,
        upright="H",
        n=2,
        rects=(higher_x, lower_x),
        dz=50_000,
        weight=1,
        family="test",
        proven_optimal=True,
    )
    layer = partial_layer(sku, 1, deck_l=1_000_000, deck_w=1_000_000)
    assert len(layer.placements) == 1
    assert layer.placements[0].rect == lower_x


# --------------------------------------------------------------------------
# height_bands
# --------------------------------------------------------------------------


def _item(key, dz, sku_index=0, weight=1000, dx=100, dy=100):
    return Item(key=key, sku_index=sku_index, dx=dx, dy=dy, dz=dz, weight=weight, top_only=False)


def test_height_bands_tol_zero_groups_exact_heights_only():
    items = [_item(0, dz=300), _item(1, dz=299), _item(2, dz=300, sku_index=1)]
    bands = height_bands(items, tol_ppm=0)
    assert [sorted(i.key for i in band) for band in bands] == [[0, 2], [1]]


def test_height_bands_tol_150000_groups_within_15pct():
    # anchor 1000; 850 is exactly the 15% floor (1000 * (1 - 0.15) = 850)
    # and must join; 849 must not.
    items = [_item(0, dz=1000), _item(1, dz=850), _item(2, dz=849)]
    bands = height_bands(items, tol_ppm=150_000)
    assert [sorted(i.key for i in band) for band in bands] == [[0, 1], [2]]


def test_height_bands_sorted_by_height_desc_then_sku_order():
    items = [_item(0, dz=100, sku_index=5), _item(1, dz=300, sku_index=2), _item(2, dz=300, sku_index=1)]
    bands = height_bands(items, tol_ppm=0)
    assert [i.key for band in bands for i in band] == [2, 1, 0]


def test_height_bands_empty_input():
    assert height_bands([], tol_ppm=0) == []


# --------------------------------------------------------------------------
# pack_bands
# --------------------------------------------------------------------------


def test_pack_bands_fits_one_layer_both_placers():
    """Criterion 3's shape: 8 small cases, easily fits one layer."""
    items = [
        _item(i, dz=250_000, weight=10_000_000, dx=400_000, dy=300_000, sku_index=i % 2) for i in range(8)
    ]
    budget = _budget()
    for placer in ("extreme_point", "max_rects"):
        layers = pack_bands([items], placer, budget, kind="mixed")
        assert len(layers) == 1
        assert layers[0].kind == "mixed"
        assert len(layers[0].placements) == 8
        assert layers[0].height == 250_000


def test_pack_bands_weight_cap_splits_into_two_layers():
    """A band whose total weight exceeds `budget.payload` must split
    across more than one layer, none of which alone exceeds the cap."""
    items = [_item(i, dz=100_000, weight=400, dx=100_000, dy=100_000) for i in range(3)]
    budget = _budget(payload=900)  # first 2 items (800) fit; the 3rd (1200) doesn't
    layers = pack_bands([items], "extreme_point", budget, kind="mixed")
    assert len(layers) == 2
    assert sorted(len(layer.placements) for layer in layers) == [1, 2]
    total_placed = sum(len(layer.placements) for layer in layers)
    assert total_placed == 3
    for layer in layers:
        assert layer.weight() <= budget.payload


def test_pack_bands_centres_the_layer():
    """A layer packed off-centre by the placer still ends up centred on
    the deck (C6)."""
    items = [_item(0, dz=100_000, weight=1, dx=100_000, dy=100_000)]
    budget = _budget()
    layers = pack_bands([items], "extreme_point", budget, kind="mixed")
    assert len(layers) == 1
    rect = layers[0].placements[0].rect
    assert rect.x == (budget.deck_l - rect.dx) // 2
    assert rect.y == (budget.deck_w - rect.dy) // 2


def test_pack_bands_two_bands_stay_separate_layers():
    band_a = [_item(0, dz=300_000, weight=1, dx=100_000, dy=100_000)]
    band_b = [_item(1, dz=200_000, weight=1, dx=100_000, dy=100_000)]
    layers = pack_bands([band_a, band_b], "extreme_point", _budget(), kind="mixed")
    assert [layer.height for layer in layers] == [300_000, 200_000]


# --------------------------------------------------------------------------
# centre
# --------------------------------------------------------------------------


def test_centre_shifts_offcentre_layer_to_deck_centre():
    rect = Rect(x=0, y=0, dx=100_000, dy=100_000)
    item = Item(key=0, sku_index=0, dx=100_000, dy=100_000, dz=50_000, weight=1, top_only=False)
    layer = LayerPlan(kind="mixed", height=50_000, placements=(Placed(item=item, rect=rect),))
    centred = centre(layer, deck_l=1_000_000, deck_w=500_000)
    got = centred.placements[0].rect
    assert got.x == (1_000_000 - 100_000) // 2
    assert got.y == (500_000 - 100_000) // 2
    assert got.dx == rect.dx and got.dy == rect.dy


def test_centre_rounds_offset_down_to_whole_micron():
    """deck_l - bbox_w is odd, so the centring offset must floor, not
    round to nearest or raise on the fraction."""
    rect = Rect(x=0, y=0, dx=99_999, dy=100_000)
    item = Item(key=0, sku_index=0, dx=99_999, dy=100_000, dz=50_000, weight=1, top_only=False)
    layer = LayerPlan(kind="mixed", height=50_000, placements=(Placed(item=item, rect=rect),))
    centred = centre(layer, deck_l=1_000_000, deck_w=500_000)
    expected_offset_x = (1_000_000 - 99_999) // 2
    assert expected_offset_x == 450_000  # 900001 // 2 floors to 450000
    assert centred.placements[0].rect.x == expected_offset_x


def test_centre_already_centred_layer_is_a_noop():
    rect = Rect(x=450_000, y=200_000, dx=100_000, dy=100_000)
    item = Item(key=0, sku_index=0, dx=100_000, dy=100_000, dz=50_000, weight=1, top_only=False)
    layer = LayerPlan(kind="full", height=50_000, placements=(Placed(item=item, rect=rect),))
    centred = centre(layer, deck_l=1_000_000, deck_w=500_000)
    assert centred == layer


def test_centre_empty_layer_is_a_noop():
    layer = LayerPlan(kind="mixed", height=0, placements=())
    assert centre(layer, deck_l=1_000_000, deck_w=500_000) is layer


# --------------------------------------------------------------------------
# R17 (S4-M1): pack_bands fails loudly, never silently drops items
# --------------------------------------------------------------------------


def test_r17_pack_bands_raises_when_a_weight_capped_subset_cannot_be_placed():
    """R17: if the weight-capped leading subset the placer is offered
    can't be placed at all (simulated here with a footprint far bigger
    than the deck, which no placer can ever place), `pack_bands` must
    raise `AssertionError` -- never silently `break` and drop the rest
    of the band."""
    oversized_item = _item(0, dz=100_000, weight=1, dx=2_000_000, dy=2_000_000)
    budget = _budget()  # deck is DECK_L x DECK_W = 1,219,200 x 1,016,000 um
    with pytest.raises(AssertionError):
        pack_bands([[oversized_item]], "extreme_point", budget, kind="mixed")
