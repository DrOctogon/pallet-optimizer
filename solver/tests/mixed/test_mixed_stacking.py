"""Tests for stacking rules (task S3): support (C3), crush (C4), can_add,
density. Spec: C3, C4, C5, §5.3.
"""

from fractions import Fraction

import pytest
from palletopt_solver.mixed.geom import Budget, Item, LayerPlan, Placed, Rect
from palletopt_solver.mixed.stacking import (
    can_add,
    cog_offset_mm,
    cog_within_limit,
    crush_loads,
    density,
    stack_moments,
    support_ok,
)


def _item(key, dz, weight, dx=100, dy=100, sku_index=0, top_only=False):
    return Item(key=key, sku_index=sku_index, dx=dx, dy=dy, dz=dz, weight=weight, top_only=top_only)


def _budget(
    usable_h=10_000,
    payload=10_000_000,
    min_support_ppm=750_000,
    crush_limit=(None,) * 8,
    max_cog_um=None,
):
    return Budget(
        deck_l=1000,
        deck_w=1000,
        usable_h=usable_h,
        payload=payload,
        min_support_ppm=min_support_ppm,
        crush_limit=crush_limit,
        max_cog_um=max_cog_um,
    )


# --------------------------------------------------------------------------
# support_ok
# --------------------------------------------------------------------------


def test_support_exactly_75pct_passes():
    """A dy=1 lower strip makes overlap area numerically equal to its
    width, so the 75%/74.99% boundary is exact without any fractional
    micrometres."""
    upper_item = _item(key=1, dz=300, weight=1000, dx=10_000, dy=1)
    upper = LayerPlan(
        kind="mixed",
        height=300,
        placements=(Placed(item=upper_item, rect=Rect(x=0, y=0, dx=10_000, dy=1)),),
    )
    lower_item = _item(key=2, dz=250, weight=500, dx=7_500, dy=1, sku_index=1)
    lower = LayerPlan(
        kind="mixed",
        height=250,
        placements=(Placed(item=lower_item, rect=Rect(x=0, y=0, dx=7_500, dy=1)),),
    )
    assert support_ok(lower, upper, min_support_ppm=750_000) is True


def test_support_74_99pct_fails():
    upper_item = _item(key=1, dz=300, weight=1000, dx=10_000, dy=1)
    upper = LayerPlan(
        kind="mixed",
        height=300,
        placements=(Placed(item=upper_item, rect=Rect(x=0, y=0, dx=10_000, dy=1)),),
    )
    lower_item = _item(key=2, dz=250, weight=500, dx=7_499, dy=1, sku_index=1)
    lower = LayerPlan(
        kind="mixed",
        height=250,
        placements=(Placed(item=lower_item, rect=Rect(x=0, y=0, dx=7_499, dy=1)),),
    )
    assert support_ok(lower, upper, min_support_ppm=750_000) is False


def test_short_case_below_gives_no_support():
    """Layer below has a flush case elsewhere and a short (non-flush) case
    directly under the upper case; the short case contributes nothing."""
    flush_elsewhere = _item(key=1, dz=300, weight=500, dx=100, dy=100)
    short_below = _item(key=2, dz=200, weight=400, dx=100, dy=100, sku_index=1)
    lower = LayerPlan(
        kind="mixed",
        height=300,  # nominal layer height set by flush_elsewhere
        placements=(
            Placed(item=flush_elsewhere, rect=Rect(x=0, y=0, dx=100, dy=100)),
            Placed(item=short_below, rect=Rect(x=200, y=0, dx=100, dy=100)),
        ),
    )
    upper_item = _item(key=3, dz=200, weight=600, dx=100, dy=100, sku_index=2)
    upper = LayerPlan(
        kind="mixed",
        height=200,
        placements=(Placed(item=upper_item, rect=Rect(x=200, y=0, dx=100, dy=100)),),
    )
    assert support_ok(lower, upper, min_support_ppm=750_000) is False


def test_support_with_rotated_rects():
    """Rotation is just dx/dy swapped in the rect; overlap math is
    unaffected by which item dimension maps to which rect axis."""
    lower_item = _item(key=1, dz=250, weight=500, dx=100, dy=200, sku_index=0)
    lower = LayerPlan(
        kind="full",
        height=250,
        placements=(Placed(item=lower_item, rect=Rect(x=0, y=0, dx=200, dy=100)),),  # rotated 90deg
    )
    upper_item = _item(key=2, dz=250, weight=400, dx=200, dy=100, sku_index=1)
    upper = LayerPlan(
        kind="full",
        height=250,
        placements=(Placed(item=upper_item, rect=Rect(x=0, y=0, dx=200, dy=100)),),
    )
    assert support_ok(lower, upper, min_support_ppm=1_000_000) is True


def test_support_multiple_placements_all_must_pass():
    """support_ok requires every placement in the upper layer to clear the
    threshold, not just the layer on average."""
    flush = _item(key=1, dz=250, weight=500, dx=200, dy=100)
    lower = LayerPlan(
        kind="full",
        height=250,
        placements=(Placed(item=flush, rect=Rect(x=0, y=0, dx=200, dy=100)),),
    )
    good = _item(key=2, dz=250, weight=400, dx=100, dy=100, sku_index=1)
    bad = _item(key=3, dz=250, weight=400, dx=100, dy=100, sku_index=2)
    upper = LayerPlan(
        kind="mixed",
        height=250,
        placements=(
            Placed(item=good, rect=Rect(x=0, y=0, dx=100, dy=100)),  # fully over lower: 100%
            Placed(item=bad, rect=Rect(x=150, y=0, dx=100, dy=100)),  # half over lower: 50%
        ),
    )
    assert support_ok(lower, upper, min_support_ppm=750_000) is False


# --------------------------------------------------------------------------
# crush_loads
# --------------------------------------------------------------------------


def test_crush_column_stack_of_5_identical_layers():
    case_weight = 1000
    layers = []
    for i in range(5):
        item = _item(key=i, dz=250, weight=case_weight, dx=1000, dy=1000, sku_index=0)
        rect = Rect(x=0, y=0, dx=1000, dy=1000)
        layers.append(LayerPlan(kind="full", height=250, placements=(Placed(item=item, rect=rect),)))
    loads = crush_loads(layers)
    assert len(loads) == 5
    # top layer: nothing above it
    assert loads[4] == [0]
    # each layer below carries one more case weight than the layer above it
    assert loads[3] == [1 * case_weight]
    assert loads[2] == [2 * case_weight]
    assert loads[1] == [3 * case_weight]
    assert loads[0] == [4 * case_weight]


def test_crush_s_i1_counterexample_one_upper_case_over_one_of_two_flush():
    """S-I1: C over A only (not touching B) must load only A, not split
    evenly across the whole lower layer."""
    a = _item(key=1, dz=250, weight=500, dx=100, dy=100, sku_index=0)
    b = _item(key=2, dz=250, weight=500, dx=100, dy=100, sku_index=1)
    lower = LayerPlan(
        kind="mixed",
        height=250,
        placements=(
            Placed(item=a, rect=Rect(x=0, y=0, dx=100, dy=100)),
            Placed(item=b, rect=Rect(x=100, y=0, dx=100, dy=100)),
        ),
    )
    c = _item(key=3, dz=250, weight=900, dx=100, dy=100, sku_index=2)
    upper = LayerPlan(
        kind="mixed",
        height=250,
        placements=(Placed(item=c, rect=Rect(x=0, y=0, dx=100, dy=100)),),  # directly over A only
    )
    loads = crush_loads([lower, upper])
    assert loads[1] == [0]
    # a (index 0) gets all of c's weight; b (index 1) gets none
    assert loads[0] == [900, 0]


def test_crush_three_layer_stack_conserves_mg():
    """Three layers with uneven weights and overlaps: the total mg
    distributed never gains or loses weight, even with the
    largest-remainder integer apportionment."""
    a = _item(key=1, dz=250, weight=700, dx=300, dy=100, sku_index=0)
    b = _item(key=2, dz=250, weight=700, dx=300, dy=100, sku_index=1)
    bottom = LayerPlan(
        kind="mixed",
        height=250,
        placements=(
            Placed(item=a, rect=Rect(x=0, y=0, dx=300, dy=100)),
            Placed(item=b, rect=Rect(x=300, y=0, dx=300, dy=100)),
        ),
    )
    # middle layer: one case straddling both a and b, overlap 200 over a, 100 over b
    mid_item = _item(key=3, dz=250, weight=333, dx=300, dy=100, sku_index=2)
    middle = LayerPlan(
        kind="mixed",
        height=250,
        placements=(Placed(item=mid_item, rect=Rect(x=200, y=0, dx=300, dy=100)),),
    )
    # top layer: one case fully over the middle case
    top_item = _item(key=4, dz=250, weight=211, dx=300, dy=100, sku_index=3)
    top = LayerPlan(
        kind="mixed",
        height=250,
        placements=(Placed(item=top_item, rect=Rect(x=200, y=0, dx=300, dy=100)),),
    )
    loads = crush_loads([bottom, middle, top])
    assert loads[2] == [0]
    # middle carries top's full weight (T = weight + load = 211 + 0 = 211)
    assert loads[1] == [211]
    # bottom carries mid's weight + mid's own load, split over a/b by overlap
    mid_total = mid_item.weight + loads[1][0]
    assert sum(loads[0]) == mid_total
    # overlap ratio a:b is 100:200 (1:2) -> b carries roughly twice a's load
    assert loads[0][1] > loads[0][0]
    assert loads[0] == [181, 363]


def test_crush_non_flush_case_carries_nothing():
    flush = _item(key=1, dz=300, weight=500, dx=100, dy=100)
    short = _item(key=2, dz=200, weight=400, dx=100, dy=100, sku_index=1)
    lower = LayerPlan(
        kind="mixed",
        height=300,
        placements=(
            Placed(item=flush, rect=Rect(x=0, y=0, dx=100, dy=100)),
            Placed(item=short, rect=Rect(x=200, y=0, dx=100, dy=100)),
        ),
    )
    upper_item = _item(key=3, dz=200, weight=600, dx=100, dy=100, sku_index=2)
    upper = LayerPlan(
        kind="mixed",
        height=200,
        placements=(Placed(item=upper_item, rect=Rect(x=200, y=0, dx=100, dy=100)),),  # over the short case
    )
    loads = crush_loads([lower, upper])
    assert loads[1] == [0]
    # short case (index 1 of lower) gets nothing: it isn't touching upper (non-flush, no contact)
    assert loads[0][1] == 0


# --------------------------------------------------------------------------
# density
# --------------------------------------------------------------------------


def test_density_is_exact_fraction():
    item = _item(key=1, dz=250, weight=700, dx=300, dy=200)
    rect = Rect(x=0, y=0, dx=300, dy=200)
    layer = LayerPlan(kind="full", height=250, placements=(Placed(item=item, rect=rect),))
    assert density(layer) == Fraction(700, 300 * 200)


def test_density_not_evenly_divisible_stays_exact():
    item = _item(key=1, dz=250, weight=1, dx=100, dy=300)
    rect = Rect(x=0, y=0, dx=100, dy=300)
    layer = LayerPlan(kind="full", height=250, placements=(Placed(item=item, rect=rect),))
    assert density(layer) == Fraction(1, 30_000)
    assert density(layer) != 1 / 30_000  # Fraction, not float


# --------------------------------------------------------------------------
# can_add
# --------------------------------------------------------------------------


def _full_layer(key, weight, dz=250, dx=1000, dy=1000, sku_index=0):
    item = _item(key=key, dz=dz, weight=weight, dx=dx, dy=dy, sku_index=sku_index)
    rect = Rect(x=0, y=0, dx=dx, dy=dy)
    return LayerPlan(kind="full", height=dz, placements=(Placed(item=item, rect=rect),))


def test_can_add_first_layer_on_empty_pallet_deck_supports_fully():
    layer = _full_layer(key=1, weight=1000)
    budget = _budget()
    assert can_add([], layer, budget) is True


def test_can_add_refuses_when_height_exceeded():
    layer1 = _full_layer(key=1, weight=1000, dz=600)
    layer2 = _full_layer(key=2, weight=1000, dz=600)
    budget = _budget(usable_h=1000)  # 600 + 600 = 1200 > 1000
    assert can_add([layer1], layer2, budget) is False


def test_can_add_refuses_when_weight_exceeded():
    layer1 = _full_layer(key=1, weight=6000)
    layer2 = _full_layer(key=2, weight=6000)
    budget = _budget(payload=10_000)
    assert can_add([layer1], layer2, budget) is False


def test_can_add_refuses_when_support_fails():
    lower_item = _item(key=1, dz=250, weight=500, dx=100, dy=1)
    lower_rect = Rect(x=0, y=0, dx=100, dy=1)
    lower = LayerPlan(kind="full", height=250, placements=(Placed(item=lower_item, rect=lower_rect),))
    upper_item = _item(key=2, dz=250, weight=500, dx=1000, dy=1, sku_index=1)
    upper_rect = Rect(x=0, y=0, dx=1000, dy=1)
    upper = LayerPlan(kind="mixed", height=250, placements=(Placed(item=upper_item, rect=upper_rect),))
    budget = _budget()
    assert can_add([lower], upper, budget) is False  # only 10% support


def test_can_add_refuses_when_crush_exceeded():
    bottom = _full_layer(key=1, weight=1000, sku_index=0)
    top = _full_layer(key=2, weight=1000, sku_index=1)
    budget = _budget(crush_limit=(500, None))  # bottom's limit (500 mg) < top's weight (1000 mg)
    assert can_add([bottom], top, budget) is False


def test_can_add_passes_when_crush_within_limit():
    bottom = _full_layer(key=1, weight=1000, sku_index=0)
    top = _full_layer(key=2, weight=1000, sku_index=1)
    budget = _budget(crush_limit=(2000, None))
    assert can_add([bottom], top, budget) is True


def test_can_add_refuses_another_layer_on_top_only_top():
    top_only_item = _item(key=1, dz=250, weight=1000, top_only=True)
    top_layer = LayerPlan(
        kind="top",
        height=250,
        placements=(Placed(item=top_only_item, rect=Rect(x=0, y=0, dx=1000, dy=1000)),),
    )
    next_layer = _full_layer(key=2, weight=1000, sku_index=1)
    budget = _budget()
    assert can_add([top_layer], next_layer, budget) is False


# --------------------------------------------------------------------------
# Task S9 (B1-B7): load-balance moments and the optional cog limit
# --------------------------------------------------------------------------


def _quadrant_layer(key, x, y, weight=1000, dx=500, dy=500, sku_index=0):
    """A layer whose one case fills a 500x500 quadrant of the 1000x1000
    `_budget()` deck at `(x, y)` -- `(0, 0)` or `(500, 500)` give
    exact, hand-checkable offsets (see the calling tests' docstrings)."""
    item = _item(key=key, dz=250, weight=weight, dx=dx, dy=dy, sku_index=sku_index)
    rect = Rect(x=x, y=y, dx=dx, dy=dy)
    return LayerPlan(kind="full", height=250, placements=(Placed(item=item, rect=rect),))


def test_layer_moments_quadrant_corner_offset_exact():
    """One 500x500 case at the deck's (0, 0) corner: centroid (250,
    250) against a deck centre of (500, 500) -- offset
    sqrt(250^2+250^2) = 353.5533... um = 0.35355339 mm. `stack_moments`
    first (exact integers, B4's own `Mx - W*Lx` form), then the
    irrational display value via `cog_offset_mm`."""
    layer = _quadrant_layer(key=1, x=0, y=0)
    budget = _budget()
    w, mx, my = stack_moments([layer])
    assert (w, mx, my) == (1000, 1000 * 500, 1000 * 500)
    offset = cog_offset_mm([layer], budget)
    assert offset == pytest.approx(0.35355339, abs=1e-6)


def test_cog_within_limit_exact_boundary_no_floats():
    """Same corner layer: the exact boundary of B4's integer test is
    `L >= sqrt(125_000) = 353.55...`, so `L=353` must fail and `L=354`
    must pass -- the boundary itself, not just comfortably inside/outside."""
    layer = _quadrant_layer(key=1, x=0, y=0)
    budget = _budget()
    assert cog_within_limit([layer], 353, budget) is False
    assert cog_within_limit([layer], 354, budget) is True


def test_stack_moments_sums_across_layers_and_can_cancel_offset():
    """Two congruent quadrant layers in opposite corners average to the
    exact deck centre (0 offset) -- proof `stack_moments` really sums
    every layer's own moments rather than looking at only one of them."""
    layer_a = _quadrant_layer(key=1, x=0, y=0)
    layer_b = _quadrant_layer(key=2, x=500, y=500, sku_index=1)
    budget = _budget()
    assert cog_offset_mm([layer_a, layer_b], budget) == 0.0
    assert cog_within_limit([layer_a, layer_b], 0, budget) is True


def test_cog_offset_mm_zero_for_empty_stack():
    """Spec B1: a build with no placements has offset 0."""
    budget = _budget()
    assert cog_offset_mm([], budget) == 0.0
    assert cog_within_limit([], 0, budget) is True


def test_can_add_balance_b3_empty_pallet_always_accepted_regardless_of_offset():
    """Spec B3: a single layer on an empty pallet is always accepted,
    even against the tightest possible limit -- balance is never
    checked when `pallet` is empty."""
    layer = _quadrant_layer(key=1, x=0, y=0)
    budget = _budget(max_cog_um=0)
    assert can_add([], layer, budget) is True


def test_can_add_balance_b4_refuses_over_limit_on_non_empty_pallet():
    """Spec B3/B4: once the pallet already has a layer, the *combined*
    stack after adding the candidate must satisfy the limit -- the
    candidate here is congruent with and flush atop the existing
    corner layer (100% support), so only the balance check can be the
    reason this is refused."""
    existing = _quadrant_layer(key=1, x=0, y=0)
    candidate = _quadrant_layer(key=2, x=0, y=0, sku_index=1)
    budget = _budget(max_cog_um=353)  # same corner offset as the single-layer test: fails at 353
    assert can_add([existing], candidate, budget) is False


def test_can_add_balance_b4_passes_within_limit_on_non_empty_pallet():
    existing = _quadrant_layer(key=1, x=0, y=0)
    candidate = _quadrant_layer(key=2, x=0, y=0, sku_index=1)
    budget = _budget(max_cog_um=354)
    assert can_add([existing], candidate, budget) is True


def test_can_add_balance_b2_no_limit_never_refuses_on_balance():
    """Spec B2: `max_cog_um=None` (the default) must never refuse on
    balance, however off-centre the combined stack is."""
    existing = _quadrant_layer(key=1, x=0, y=0)
    candidate = _quadrant_layer(key=2, x=0, y=0, sku_index=1)
    budget = _budget(max_cog_um=None)
    assert can_add([existing], candidate, budget) is True
