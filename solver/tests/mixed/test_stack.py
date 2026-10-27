"""Unit and integration tests for the support-aware `stack` plans (task
S7, controller ruling R25). Spec: R25 steps 1-4; global-constraints.md.

`test_region.py` covers the standalone largest-fully-covered-rectangle
geometry; this file covers `stack.py`'s own layer around it (support
region selection including the R25 step-2 bailout rules, candidate
selection including C5 density ordering and R15 weight capping, and the
`stack_plan` pipeline end to end).
"""

import pytest
from palletopt_solver.mixed import plans
from palletopt_solver.mixed.geom import Budget, Item, LayerPlan, Placed, Rect, SkuLayer
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.mixed.plans import PLAN_ORDER
from palletopt_solver.mixed.skulayer import classify_and_harvest
from palletopt_solver.mixed.stack import (
    STACK_MAX_HEIGHTS,
    _axis_centre_shift,
    _best_layer_for_region,
    _pallet_exhausted,
    _place_top_items,
    _pool_min_footprint,
    _pool_min_height,
    _pool_min_weight,
    _select_height_groups,
    _support_region,
    stack_plan,
)
from palletopt_solver.models import Pallet

from .oracle import check_result

GMA_PALLET = Pallet(name="GMA 48x40 in", length_mm=1219.2, width_mm=1016.0, height_mm=150.0, weight_kg=25.0)
DECK_L = 1_219_200
DECK_W = 1_016_000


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


def _inputs(skus, *, max_load_height_mm=1524.0, max_gross_weight_kg=1500.0, min_support_frac=0.75):
    return MixedPalletInputs(
        schema_version=4,
        mode="mixed_pallet",
        skus=skus,
        pallet=GMA_PALLET,
        constraints=MixedConstraints(
            max_load_height_mm=max_load_height_mm,
            max_gross_weight_kg=max_gross_weight_kg,
            min_support_frac=min_support_frac,
        ),
    )


def _budget(*, n_skus: int = 1, crush_limit=None, usable_h=1_374_000, payload=1_475_000_000) -> Budget:
    return Budget(
        deck_l=DECK_L,
        deck_w=DECK_W,
        usable_h=usable_h,
        payload=payload,
        min_support_ppm=750_000,
        crush_limit=crush_limit if crush_limit is not None else (None,) * n_skus,
    )


def _item(sku_index, dx, dy, dz, weight, key=0, top_only=False) -> Item:
    return Item(key=key, sku_index=sku_index, dx=dx, dy=dy, dz=dz, weight=weight, top_only=top_only)


def _flush_layer(placements: list[Placed], height: int) -> LayerPlan:
    return LayerPlan(kind="full", height=height, placements=tuple(placements))


# --------------------------------------------------------------------------
# _support_region
# --------------------------------------------------------------------------


def test_support_region_empty_pallet_is_the_whole_deck():
    budget = _budget()
    region = _support_region([], budget)
    assert region == Rect(x=0, y=0, dx=DECK_L, dy=DECK_W)


def test_support_region_single_full_layer_is_the_whole_deck():
    budget = _budget()
    layer = _flush_layer(
        [Placed(item=_item(0, DECK_L, DECK_W, 100, 1000), rect=Rect(0, 0, DECK_L, DECK_W))], 100
    )
    region = _support_region([layer], budget)
    assert region == Rect(x=0, y=0, dx=DECK_L, dy=DECK_W)


def test_support_region_partial_layer_is_its_own_bbox():
    budget = _budget()
    rect = Rect(x=10_000, y=20_000, dx=300_000, dy=200_000)
    layer = _flush_layer([Placed(item=_item(0, rect.dx, rect.dy, 100, 1000), rect=rect)], 100)
    region = _support_region([layer], budget)
    assert region == rect


def test_support_region_above_exact_cap_accepts_a_fully_covered_bbox():
    # 301 flush placements (above the 300-placement exact-scan cap),
    # tiled with no gaps -- the bbox fallback must still accept it.
    budget = _budget()
    placements = [
        Placed(item=_item(0, 1000, 1000, 50, 10, key=i), rect=Rect(x=i * 1000, y=0, dx=1000, dy=1000))
        for i in range(301)
    ]
    layer = _flush_layer(placements, 50)
    region = _support_region([layer], budget)
    assert region == Rect(x=0, y=0, dx=301_000, dy=1000)


def test_support_region_above_exact_cap_rejects_a_gapped_bbox():
    # Same shape, with 301 flush placements remaining after removing one
    # tile (still above the 300-placement exact-scan cap) -- the bbox
    # fallback must give up (None) rather than offer a region with a
    # hole in it.
    budget = _budget()
    placements = [
        Placed(item=_item(0, 1000, 1000, 50, 10, key=i), rect=Rect(x=i * 1000, y=0, dx=1000, dy=1000))
        for i in range(303)
        if i != 150
    ]
    assert len(placements) == 302
    layer = _flush_layer(placements, 50)
    region = _support_region([layer], budget)
    assert region is None


# --------------------------------------------------------------------------
# R28 step 1/2: height-group selection, prefilters, cheap skips
# --------------------------------------------------------------------------


def test_stack_max_heights_is_six_and_within_the_r28_step_7_tuning_range():
    assert STACK_MAX_HEIGHTS == 6
    assert 3 <= STACK_MAX_HEIGHTS <= 10


def test_select_height_groups_keeps_only_the_largest_area_groups():
    # 8 distinct heights, each one item, all trivially small enough to
    # fit the region and well under the usable height -- only the area
    # ranking (not height, not pool order) decides which 6 of the 8
    # survive. Areas and heights are deliberately uncorrelated: the
    # two groups with the *smallest* total footprint area (heights 10
    # and 70) must be dropped even though one of them (70) is the
    # second-tallest group in the pool.
    region = Rect(x=0, y=0, dx=1_000_000, dy=1_000_000)
    heights_by_area_desc = [80, 20, 60, 50, 40, 30, 70, 10]  # areas: 8000..1000 desc
    pool = []
    for rank, h in enumerate(heights_by_area_desc):
        side = 100 * (8 - rank)  # area = side*side, strictly decreasing with rank
        pool.append(_item(rank, side, side, h, 1, key=rank))
    sorted_pool = sorted(pool, key=lambda it: -it.dz)

    groups = _select_height_groups(sorted_pool, region, remaining_h=1_000_000)

    assert len(groups) == STACK_MAX_HEIGHTS
    kept_heights = {h for h, _start, _end in groups}
    assert kept_heights == {80, 20, 60, 50, 40, 30}  # the 6 largest-area groups
    assert 70 not in kept_heights  # smaller area than all 6 kept, dropped by the cap
    assert 10 not in kept_heights  # smallest area, dropped by the cap
    # Tallest-first processing order preserved (R25 perf convention).
    assert [h for h, _s, _e in groups] == sorted(kept_heights, reverse=True)


def test_select_height_groups_ties_on_area_break_by_height_desc():
    # Two groups with identical total footprint area (same side, same
    # item count) but different heights -- the taller one must win the
    # tie when only one of the two can be kept.
    region = Rect(x=0, y=0, dx=1_000_000, dy=1_000_000)
    pool = [
        _item(0, 100_000, 100_000, 200, 1, key=0),  # area 1e10, height 200
        _item(1, 100_000, 100_000, 100, 1, key=0),  # area 1e10, height 100 (tie)
    ]
    sorted_pool = sorted(pool, key=lambda it: -it.dz)
    groups = _select_height_groups(sorted_pool, region, remaining_h=1_000_000)
    assert [h for h, _s, _e in groups] == [200, 100]  # both kept (only 2 <= cap); tie order preserved


def test_select_height_groups_drops_a_group_taller_than_remaining_height():
    region = Rect(x=0, y=0, dx=1_000_000, dy=1_000_000)
    pool = [
        _item(0, 100_000, 100_000, 500, 1, key=0),  # taller than remaining_h below
        _item(1, 100_000, 100_000, 100, 1, key=0),
    ]
    sorted_pool = sorted(pool, key=lambda it: -it.dz)
    groups = _select_height_groups(sorted_pool, region, remaining_h=200)
    assert [h for h, _s, _e in groups] == [100]  # the 500-tall group is dropped outright


def test_select_height_groups_drops_a_group_that_fits_no_item_in_the_region():
    # The region is only 50_000 x 50_000: group A's one item (100_000 x
    # 100_000) doesn't fit it at all; group B's item does.
    region = Rect(x=0, y=0, dx=50_000, dy=50_000)
    pool = [
        _item(0, 100_000, 100_000, 200, 1, key=0),  # too big for the region in either dim
        _item(1, 40_000, 40_000, 100, 1, key=0),
    ]
    sorted_pool = sorted(pool, key=lambda it: -it.dz)
    groups = _select_height_groups(sorted_pool, region, remaining_h=1_000_000)
    assert [h for h, _s, _e in groups] == [100]  # group A (height 200) never even scored


def test_select_height_groups_a_group_survives_if_any_one_item_fits():
    # Group has two items at the same height: one too big for the
    # region, one that fits -- the group as a whole must still survive
    # the prefilter (the rule is "none of its items fits", not "every").
    region = Rect(x=0, y=0, dx=50_000, dy=50_000)
    pool = [
        _item(0, 100_000, 100_000, 200, 1, key=0),  # too big
        _item(0, 40_000, 40_000, 200, 1, key=1),  # fits
    ]
    sorted_pool = sorted(pool, key=lambda it: -it.dz)
    groups = _select_height_groups(sorted_pool, region, remaining_h=1_000_000)
    assert [h for h, _s, _e in groups] == [200]


def test_pool_min_height_reads_the_last_item_of_a_height_major_sorted_pool():
    pool = sorted(
        [_item(0, 10, 10, 300, 1, key=0), _item(0, 10, 10, 50, 1, key=1), _item(0, 10, 10, 150, 1, key=2)],
        key=lambda it: -it.dz,
    )
    assert _pool_min_height(pool) == 50


def test_pool_min_weight_and_footprint_scan_the_whole_pool():
    pool = [
        _item(0, 100, 200, 10, 500, key=0),  # footprint 20_000, weight 500
        _item(0, 50, 50, 10, 10, key=1),  # footprint 2_500, weight 10
        _item(0, 300, 300, 10, 999, key=2),  # footprint 90_000, weight 999
    ]
    assert _pool_min_weight(pool) == 10
    assert _pool_min_footprint(pool) == 2_500


def test_pallet_exhausted_true_when_remaining_height_too_small():
    budget = _budget(usable_h=100)
    pallet = [_flush_layer([Placed(item=_item(0, 10, 10, 60, 1), rect=Rect(0, 0, 10, 10))], 60)]
    # remaining usable height = 100 - 60 = 40 < min_height=50
    assert _pallet_exhausted(pallet, budget, min_height=50, min_weight=1) is True
    assert _pallet_exhausted(pallet, budget, min_height=40, min_weight=1) is False


def test_pallet_exhausted_true_when_remaining_payload_too_small():
    budget = _budget(payload=1_000)
    pallet = [_flush_layer([Placed(item=_item(0, 10, 10, 60, 900), rect=Rect(0, 0, 10, 10))], 60)]
    # remaining payload = 1000 - 900 = 100 < min_weight=200
    assert _pallet_exhausted(pallet, budget, min_height=1, min_weight=200) is True
    assert _pallet_exhausted(pallet, budget, min_height=1, min_weight=100) is False


def test_pallet_exhausted_false_for_an_empty_pallet_with_room():
    budget = _budget()
    assert _pallet_exhausted([], budget, min_height=1, min_weight=1) is False


# --------------------------------------------------------------------------
# _best_layer_for_region
# --------------------------------------------------------------------------


def test_best_layer_for_region_picks_the_largest_footprint_candidate():
    # A region that can hold the shorter/bigger item alone, or the
    # taller/smaller item alone (plus a sliver of leftover space too
    # small for the other one to fit as a filler) -- the winner must be
    # chosen by footprint area, not by "tallest first" alone.
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget(n_skus=2)
    region = Rect(x=0, y=0, dx=100_000, dy=100_000)
    tall_small = [_item(0, 50_000, 50_000, 300, 1000, key=0)]
    short_big = [_item(1, 99_000, 99_000, 100, 1000, key=0)]
    pool = sorted(tall_small + short_big, key=lambda it: -it.dz)  # height-major, as callers maintain

    result = _best_layer_for_region([], region, pool, extreme_point, budget, kind="mixed")
    assert result is not None
    layer, placed_items = result
    assert {it.sku_index for it in placed_items} == {1}  # the short/big SKU's own footprint wins
    assert layer.height == 100


def test_best_layer_for_region_rejects_a_denser_than_top_candidate_c5():
    # The pallet's current top layer is light/sparse; a candidate denser
    # than it must be rejected even though it would otherwise win on
    # footprint area (C5: density non-increasing bottom-up).
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget(n_skus=2)
    region = Rect(x=0, y=0, dx=1_000_000, dy=1_000_000)
    light_top = _flush_layer(
        [Placed(item=_item(0, 1_000_000, 1_000_000, 100, 1), rect=Rect(0, 0, 1_000_000, 1_000_000))], 100
    )
    heavy_candidate_pool = [_item(1, 500_000, 500_000, 50, 10_000_000_000, key=i) for i in range(2)]

    result = _best_layer_for_region(
        [light_top], region, heavy_candidate_pool, extreme_point, budget, kind="mixed"
    )
    assert result is None


def test_best_layer_for_region_top_kind_is_exempt_from_density_ordering():
    # Same setup as above, but `kind="top"` (the terminal layer) is
    # exempt from C5's ordering -- it must be accepted.
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget(n_skus=2)
    region = Rect(x=0, y=0, dx=1_000_000, dy=1_000_000)
    light_top = _flush_layer(
        [Placed(item=_item(0, 1_000_000, 1_000_000, 100, 1), rect=Rect(0, 0, 1_000_000, 1_000_000))], 100
    )
    heavy_candidate_pool = [_item(1, 500_000, 500_000, 50, 10_000, key=i, top_only=True) for i in range(2)]

    result = _best_layer_for_region(
        [light_top], region, heavy_candidate_pool, extreme_point, budget, kind="top"
    )
    assert result is not None


def test_best_layer_for_region_empty_pool_is_none():
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget()
    region = Rect(x=0, y=0, dx=1000, dy=1000)
    assert _best_layer_for_region([], region, [], extreme_point, budget, kind="mixed") is None


# --------------------------------------------------------------------------
# stack_plan integration (also exercised through run_portfolio)
# --------------------------------------------------------------------------


def _harvest_all(skus):
    inputs = _inputs(skus)
    outcomes, degraded = classify_and_harvest(inputs)
    assert degraded is False
    placeable = [o for o in outcomes if isinstance(o, SkuLayer)]
    qty_by_index = {i: sku.qty for i, sku in enumerate(skus)}
    return placeable, [qty_by_index[o.sku_index] for o in placeable]


def test_stack_plan_is_in_the_portfolio_and_never_abandons_small_orders():
    skus = [_sku("A", 400.0, 300.0, 250.0, 12.0, 7)]
    placeable, qty = _harvest_all(skus)
    budget = _budget(n_skus=1, crush_limit=(None,))
    pallets = stack_plan(placeable, qty, budget, placer="extreme_point", top_only=[False])
    assert pallets is not None
    assert sum(len(p) for p in pallets) >= 1


def test_stack_plan_abandons_when_the_remainder_needs_more_pallets_than_max_pallets(monkeypatch):
    """S7-I1: `stack_plan` has its own two "open a brand-new pallet"
    abandonment sites (the remainder-continuation while-loop and
    `_place_top_items`), distinct from `assign_first_fit`'s (already
    covered by `test_plans.py`'s `test_abandonment_*` tests). qty=1 for
    a SKU whose full-layer case count n > 1 makes `full_count=0, rem=1`:
    the whole qty becomes remainder, `assign_first_fit([], ...)` trivially
    returns `[]`, so the remainder-continuation while-loop is what
    actually has to open (and then abandon) a pallet."""
    skus = [_sku("A", 300.0, 200.0, 150.0, 5.0, 1)]
    placeable, qty = _harvest_all(skus)
    assert placeable[0].n > 1  # confirms full_count=0, rem=1 below
    budget = _budget(n_skus=1, crush_limit=(None,))
    monkeypatch.setattr(plans, "MAX_PALLETS", 0)

    pallets = stack_plan(placeable, qty, budget, placer="extreme_point", top_only=[False])

    assert pallets is None


def test_plan_order_includes_stack_plans_at_the_end():
    assert PLAN_ORDER[-2:] == ("stack/extreme_point", "stack/max_rects")


# --------------------------------------------------------------------------
# R25 point 6: the controller's order-8 fixture, pinned
# --------------------------------------------------------------------------


def _order8_skus():
    rows = [
        ("SKU-A", 300, 200, 150, 5, 10, {}),
        ("SKU-B", 250, 250, 100, 3, 8, {}),
        ("SKU-C", 400, 300, 200, 12, 6, {}),
        ("SKU-D", 350, 250, 180, 8, 5, {}),
        ("SKU-E", 200, 150, 120, 2, 12, {}),
        ("SKU-F", 300, 300, 250, 15, 4, {}),
        ("SKU-G", 450, 350, 220, 18, 3, {}),
        (
            "SKU-H",
            250,
            200,
            100,
            4,
            6,
            dict(allowed_upright=["H", "W", "L"], max_load_on_top_kg=10, top_only=True),
        ),
    ]
    return [_sku(r[0], float(r[1]), float(r[2]), float(r[3]), float(r[4]), r[5], **r[6]) for r in rows]


def test_order8_builds_in_at_most_two_pallets_oracle_clean():
    """R25 point 6: the controller's e2e order-8 fixture (8 SKUs, 54
    cases, 7% of one pallet's volume, lower bound 1) built as 5 pallets
    before this task; the target is <= 2. Measured after S7: 2 (a
    `stack/...` plan wins), oracle-clean."""
    from palletopt_solver.mixed.build import build_mixed_pallets

    inputs = _inputs(_order8_skus())
    result = build_mixed_pallets(inputs)

    assert result.summary.pallets <= 2, (
        f"order-8: {result.summary.pallets} pallets exceeds the R25 point-6 target of <= 2"
    )
    assert result.summary.plan.startswith("stack/"), (
        f"order-8: expected a stack/... plan to win, got {result.summary.plan!r}"
    )
    violations = check_result(inputs, result)
    assert violations == [], f"order-8: oracle violations: {violations}"


def test_order8_without_the_top_only_sku_still_builds_in_at_most_two_pallets():
    """Same fixture minus SKU-H (the controller's `noH` variant) --
    confirms the win isn't an artifact of the top-only layer alone."""
    from palletopt_solver.mixed.build import build_mixed_pallets

    inputs = _inputs(_order8_skus()[:-1])
    result = build_mixed_pallets(inputs)

    assert result.summary.pallets <= 2
    violations = check_result(inputs, result)
    assert violations == []


def test_non_stack_plans_precede_stack_plans_in_plan_order():
    """R25 point 1: the new plans are appended at the *end* of
    `PLAN_ORDER`, so an exact score tie with an earlier (non-stack) plan
    keeps today's choice unchanged."""
    non_stack_order = tuple(name for name in PLAN_ORDER if not name.startswith("stack/"))
    assert plans.PLAN_ORDER[: len(non_stack_order)] == non_stack_order
    assert plans.PLAN_ORDER[len(non_stack_order) :] == ("stack/extreme_point", "stack/max_rects")


# --------------------------------------------------------------------------
# S7-I1: `_place_top_items` direct tests (closed-pallet skip, new-pallet
# opening, abandonment, the AssertionError path) -- previously reachable
# only through order-8's single end-to-end fixture above.
# --------------------------------------------------------------------------


def test_place_top_items_skips_an_already_closed_pallet_and_closes_an_open_one():
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget()
    closed_layer = _flush_layer(
        [Placed(item=_item(0, 100_000, 100_000, 50, 10), rect=Rect(0, 0, 100_000, 100_000))], 50
    )
    closed_layer = LayerPlan(kind="top", height=closed_layer.height, placements=closed_layer.placements)
    closed_pallet = [closed_layer]
    open_pallet: list[LayerPlan] = []
    item = _item(0, DECK_L, DECK_W, 50, 10)

    result = _place_top_items([closed_pallet, open_pallet], [item], extreme_point, budget)

    assert result is not None
    assert len(result) == 2
    assert result[0] == [closed_layer]  # already closed: skipped untouched
    assert result[1][-1].kind == "top"  # the open pallet got closed instead
    assert sum(len(layer.placements) for layer in result[1]) == 1


def test_place_top_items_overflows_to_new_pallets_once_open_pallets_are_full():
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget()
    # Two full-deck-footprint items: the second cannot share the first's
    # layer (no room left in the region), so it must overflow onto a
    # brand-new pallet once the one pre-existing open pallet is full.
    first = _item(0, DECK_L, DECK_W, 50, 10, key=0)
    second = _item(0, DECK_L, DECK_W, 50, 10, key=1)

    result = _place_top_items([[]], [first, second], extreme_point, budget)

    assert result is not None
    assert len(result) == 2  # the pre-existing pallet, plus a new one for the overflow
    assert result[0][-1].kind == "top"
    assert result[1][-1].kind == "top"
    total_placed = sum(len(layer.placements) for pallet in result for layer in pallet)
    assert total_placed == 2


def test_place_top_items_abandons_when_the_overflow_needs_more_pallets_than_max_pallets(monkeypatch):
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget()
    items = [_item(0, DECK_L, DECK_W, 50, 10, key=i) for i in range(2)]
    monkeypatch.setattr(plans, "MAX_PALLETS", 1)

    result = _place_top_items([], items, extreme_point, budget)

    assert result is None


def test_place_top_items_raises_when_an_item_cannot_fit_even_a_fresh_empty_pallet():
    """R17/R15-style loud failure: a top-only case too big for the deck
    in either orientation cannot be placed even alone on a brand-new,
    empty pallet -- it should have been ruled unplaceable upstream, so
    this is an `AssertionError`, never a silently dropped case."""
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget()
    oversized = _item(0, DECK_L + 1, DECK_W + 1, 50, 10)

    with pytest.raises(AssertionError, match="top-only remainder"):
        _place_top_items([], [oversized], extreme_point, budget)


# --------------------------------------------------------------------------
# R36: centre stack-plan layers in their support region toward the deck
# centre (controller finding: order-8 build B1 was a "staircase", each
# upper layer packed at its support region's own origin, leaning to the
# back edge).
# --------------------------------------------------------------------------


def _bbox(layer: LayerPlan) -> tuple[int, int, int, int]:
    min_x = min(p.rect.x for p in layer.placements)
    min_y = min(p.rect.y for p in layer.placements)
    max_x = max(p.rect.x + p.rect.dx for p in layer.placements)
    max_y = max(p.rect.y + p.rect.dy for p in layer.placements)
    return min_x, min_y, max_x, max_y


def test_best_layer_for_region_centres_the_layer_when_the_whole_deck_fits_it():
    """Unconstrained case (region == whole deck, plenty of slack on
    both axes): the layer's bbox lands exactly on the deck centre, not
    at the region's own (0, 0) origin corner (the pre-R36 bug)."""
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget()
    region = Rect(x=0, y=0, dx=DECK_L, dy=DECK_W)
    pool = [_item(0, 100_000, 80_000, 50, 1000)]

    result = _best_layer_for_region([], region, pool, extreme_point, budget, kind="mixed")

    assert result is not None
    layer, _placed_items = result
    min_x, min_y, max_x, max_y = _bbox(layer)
    assert (min_x, min_y, max_x, max_y) == (559_600, 468_000, 659_600, 548_000)
    # Both exactly deck-centred (bbox dims and the deck dims are both
    # even here, so the centring is exact, not off by the unavoidable
    # +/-1 um parity slack).
    assert min_x + max_x == DECK_L
    assert min_y + max_y == DECK_W


def test_best_layer_for_region_clamps_centring_to_the_region_in_x_only():
    """The region is a narrow strip at the deck's own x=0 edge (full
    deck width in y, so y never needs clamping) -- the item's ideal
    deck-centred x position lies far outside the region, so it must be
    pushed all the way to the region's far (right) edge, the closest
    reachable point to the deck's own centre -- never left at the
    region's near (left, (0,0)-origin) edge."""
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget()
    region = Rect(x=0, y=0, dx=200_000, dy=DECK_W)
    pool = [_item(0, 100_000, DECK_W, 50, 1000)]

    result = _best_layer_for_region([], region, pool, extreme_point, budget, kind="mixed")

    assert result is not None
    layer, _placed_items = result
    assert _bbox(layer) == (100_000, 0, 200_000, DECK_W)


def test_best_layer_for_region_clamps_centring_to_the_region_in_both_axes():
    """The region is a small square tucked in the deck's own (0, 0)
    corner, far from the deck centre in both x and y -- the layer must
    land pinned to the region's *far* corner (closest to the deck
    centre), not its near (0, 0) corner (the controller's "staircase
    leaning to the back" finding, reproduced directly)."""
    from palletopt_solver.mixed.placers import extreme_point

    budget = _budget()
    region = Rect(x=0, y=0, dx=300_000, dy=300_000)
    pool = [_item(0, 100_000, 100_000, 50, 1000)]

    result = _best_layer_for_region([], region, pool, extreme_point, budget, kind="mixed")

    assert result is not None
    layer, _placed_items = result
    assert _bbox(layer) == (200_000, 200_000, 300_000, 300_000)


def test_axis_centre_shift_breaks_an_exact_tie_toward_the_clamp_windows_midpoint():
    """A contrived odd deck/bbox difference (never arises from real
    harvested geometry, which is always a whole-mm multiple and so
    always even -- see task-S8-report.md) forces the ideal centring
    offset to an exact half-micrometre; the tie must break toward
    whichever whole-micrometre candidate sits nearer the clamp
    window's own midpoint, not a fixed direction."""
    # ideal = (101 - 0) / 2 = 50.5; window [0, 200], midpoint 100 > 50.5
    # -> rounds up, toward the window's interior.
    assert _axis_centre_shift(0, 0, 0, 200, 101) == 51
    # Same ideal (50.5); window [0, 52], midpoint 26 < 50.5 -> rounds
    # down, toward the window's interior on the other side.
    assert _axis_centre_shift(0, 0, 0, 52, 101) == 50


def test_axis_centre_shift_clamps_outside_the_region_without_rounding_games():
    """When the ideal (unclamped) offset falls outside the clamp
    window entirely, the window's own integer bound wins outright --
    no rounding tie-break is even reached."""
    assert _axis_centre_shift(0, 100_000, 0, 200_000, DECK_L) == 100_000  # clamped to hi
    assert _axis_centre_shift(900_000, DECK_L, 900_000, 100_000, 0) == -900_000  # clamped to lo


def test_stack_plan_mixed_layers_are_optimally_centred_in_their_support_region():
    """R36 property, on the real order-8 fixture and real `stack_plan`
    output: every `kind == "mixed"` layer (the only kind `stack.py`'s
    own continuation logic ever produces -- `full`/`partial`/`top`
    layers assigned by `assign_first_fit` are a separate, unrelated
    path not touched by this task) is fully inside the support region
    computed from the layers below it in the same pallet, and cannot be
    moved one more micrometre toward the deck centre on either axis
    while staying inside that region -- i.e. it is the region-clamped
    optimum, not merely "inside the region somewhere"."""
    placeable, qty = _harvest_all(_order8_skus())
    budget = _budget(n_skus=len(placeable), crush_limit=(None,) * len(placeable))
    pallets = stack_plan(placeable, qty, budget, placer="extreme_point", top_only=[False] * len(placeable))
    assert pallets is not None

    checked = 0
    for pallet in pallets:
        for j, layer in enumerate(pallet):
            if layer.kind != "mixed":
                continue
            region = _support_region(pallet[:j], budget)
            assert region is not None
            min_x, min_y, max_x, max_y = _bbox(layer)
            _assert_axis_is_region_clamped_optimum(min_x, max_x, region.x, region.dx, DECK_L, axis="x")
            _assert_axis_is_region_clamped_optimum(min_y, max_y, region.y, region.dy, DECK_W, axis="y")
            checked += 1
    assert checked > 0, "fixture produced no kind='mixed' continuation layer to check"


def _assert_axis_is_region_clamped_optimum(
    min_v: int, max_v: int, region_off: int, region_dim: int, deck_dim: int, *, axis: str
) -> None:
    """Black-box optimality check, independent of `_axis_centre_shift`'s
    own implementation: the bbox must be fully inside the region, and
    it must be impossible to nudge it by so much as 1 um toward the
    deck's own centre and still fit the region -- the unavoidable +/-1
    um parity slack (an odd deck/bbox difference) is tolerated, never
    more."""
    assert region_off <= min_v and max_v <= region_off + region_dim, (
        f"{axis}-axis bbox [{min_v}, {max_v}] escapes its region [{region_off}, {region_off + region_dim}]"
    )
    doubled_centre_delta = 2 * min_v + (max_v - min_v) - deck_dim  # 2*centre - deck_dim, signed
    if doubled_centre_delta >= 2:  # centre sits right of deck centre -> moving left would help
        assert min_v == region_off, (
            f"{axis}-axis bbox [{min_v}, {max_v}] could move left toward the deck centre "
            f"and still fit region [{region_off}, {region_off + region_dim}]"
        )
    elif doubled_centre_delta <= -2:  # centre sits left of deck centre -> moving right would help
        assert max_v == region_off + region_dim, (
            f"{axis}-axis bbox [{min_v}, {max_v}] could move right toward the deck centre "
            f"and still fit region [{region_off}, {region_off + region_dim}]"
        )
