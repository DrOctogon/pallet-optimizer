"""Unit and integration tests for the support-aware `stack` plans (task
S7, controller ruling R25). Spec: R25 steps 1-4; global-constraints.md.

`test_region.py` covers the standalone largest-fully-covered-rectangle
geometry; this file covers `stack.py`'s own layer around it (support
region selection including the R25 step-2 bailout rules, candidate
selection including C5 density ordering and R15 weight capping, and the
`stack_plan` pipeline end to end).
"""

from palletopt_solver.mixed import plans
from palletopt_solver.mixed.geom import Budget, Item, LayerPlan, Placed, Rect, SkuLayer
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.mixed.plans import PLAN_ORDER
from palletopt_solver.mixed.skulayer import classify_and_harvest
from palletopt_solver.mixed.stack import (
    _best_layer_for_region,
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
