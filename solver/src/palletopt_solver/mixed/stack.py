"""Support-aware 'stack' plans for the mixed-pallet portfolio (task S7,
controller ruling R25). Spec: R25 steps 1-4 (`global-constraints.md`).

Controller finding behind this module: the e2e order-8 fixture (8 SKUs,
54 cases, 7% of one pallet's volume, lower bound 1) built as 5 pallets
under the existing portfolio, each mostly one small, centred mixed
layer -- `layers.pack_bands` centres each remainder band independently
(C6), so a wider remainder layer lands on a narrower one below it and
fails flush support (C3), forcing a new pallet even though the SKUs
would easily all fit on far fewer pallets. This module continues each
pallet bottom-up by packing the remainder pool directly into the exact
rectangle of deck already proven flush-supported by the layer below
(the "support region"), so every placement it makes is 100% supported
*by construction* -- `can_add` is still called for every candidate
(it's the only thing that can still reject one, on height, weight or
crush), but it can never reject one on support.

Full (and R15-capped) layers are built and first-fit assigned exactly
as `plans.separate_plan`/`plans.mixed_plan` already do
(`plans.assign_first_fit`); only the *remainder* pool goes through the
new continuation logic below.
"""

from collections.abc import Callable, Sequence
from fractions import Fraction

# R16/test convention: `plans.py`'s own functions look up `MAX_PALLETS`
# through their own module every call (so a test can monkeypatch
# `plans.MAX_PALLETS` and have every plan in the portfolio honour it);
# this module's own two "open a brand-new pallet" loops do the same --
# via the `plans` module import below, not a separate top-level binding
# of the constant, which a `plans.MAX_PALLETS` monkeypatch would miss.
from palletopt_solver.mixed import plans as _plans
from palletopt_solver.mixed.geom import Budget, Item, LayerKind, LayerPlan, Placed, Rect, SkuLayer
from palletopt_solver.mixed.placers import PLACERS
from palletopt_solver.mixed.plans import (
    _as_top_only,
    _effective_full_count,
    _full_or_capped_layer,
    _remainder_items,
    assign_first_fit,
)
from palletopt_solver.mixed.region import largest_covered_rect
from palletopt_solver.mixed.stacking import can_add, clear_overlap_cache, density

_PlacerFn = Callable[[int, int, Sequence[Item]], tuple[list[Placed], list[Item]]]

# R25 step 2: above this many flush placements in the pallet's current
# top layer, the exact largest-covered-rect scan (`region.py`,
# effectively quadratic in the flush count after coordinate
# compression) is skipped in favour of the flush set's own bounding
# box -- accepted only if that bbox itself is 100% covered (no gaps),
# else this pallet simply stops being continued (its remainder carries
# over to the next pallet, or a new one).
_REGION_EXACT_CAP = 300

# R25 perf: the candidate layer offered to the placer for one distinct
# height is "that height's own items, then every shorter item as a
# filler" (R25 step 2) -- for an instance with many distinct remainder
# heights (e.g. 150 distinct SKUs), that filler tail is close to the
# *entire* remaining pool for every one of the tallest groups, and the
# placers' own per-item cost (trying every candidate point/free-rect
# before an item can be rejected as not fitting) scales with how many
# items they're offered, not how many they place -- so re-offering
# "almost everything" to the placer, once per distinct height, once per
# continuation step, is what makes a 150-SKU instance pathological
# (measured: single call >> 60s). The candidate list offered to one
# placer call is capped at this many items -- always keeping that
# height's own items first, then as many filler items (already ordered
# "biggest/heaviest/tallest first") as fit -- since a region's area
# bounds how many cases can ever land in it regardless of how many more
# candidates are offered beyond that, this sacrifices a little
# optimality on extreme filler-choice ties for a bounded worst case,
# never correctness: `stack_plan` is one of several portfolio plans, so
# a less-than-maximal fill here can never make the *portfolio's* chosen
# result worse than before this task.
_MAX_LAYER_CANDIDATE_ITEMS = 80


def _item_sort_key(item: Item) -> tuple[int, int, int, int]:
    """Same canonical item order `layers.pack_bands` uses before handing
    items to a placer: footprint area desc, weight desc, SKU order, then
    `key` asc for full determinism."""
    return (-(item.dx * item.dy), -item.weight, item.sku_index, item.key)


def _height_major_sort_key(item: Item) -> tuple[int, int, int, int, int]:
    """R25 perf: `item.dz` descending, then `_item_sort_key` -- sorting
    the whole remainder pool once by this key lets every distinct-height
    candidate's "that height's items" and "shorter items as fillers"
    (R25 step 2) be read off as two *slices* of one already-sorted list
    (grouped by `itertools.groupby` on `dz`, then everything after that
    group), instead of re-scanning and re-sorting the whole pool from
    scratch for every one of its distinct heights -- the asymptotic
    difference between O(pool) and O(heights x pool) per continuation
    step. The filler slice (a global suffix) is consequently ordered by
    height desc first, `_item_sort_key` second -- taller/denser filler
    items offered to the placer before shorter/lighter ones, the same
    "biggest first" principle `pack_bands` already uses, just extended
    across heights since nothing in the spec orders fillers of
    different heights relative to each other."""
    return (-item.dz, *_item_sort_key(item))


def _support_region(pallet: Sequence[LayerPlan], budget: Budget) -> Rect | None:
    """R25 step 2: the rect any layer continuing `pallet` may be packed
    into -- the whole deck for an empty pallet, else the largest rect
    fully covered by the current top layer's flush cases. `None` means
    "stop continuing this pallet": no flush cases at all (never happens
    for a real, non-empty layer -- every layer has >= 1 placement at its
    own height by definition) or, above `_REGION_EXACT_CAP` flush
    placements, a bbox fallback that found a gap.
    """
    if not pallet:
        return Rect(x=0, y=0, dx=budget.deck_l, dy=budget.deck_w)

    flush = [p.rect for p in pallet[-1].flush()]
    if not flush:
        return None
    if len(flush) <= _REGION_EXACT_CAP:
        return largest_covered_rect(flush)

    min_x = min(r.x for r in flush)
    min_y = min(r.y for r in flush)
    max_x = max(r.x + r.dx for r in flush)
    max_y = max(r.y + r.dy for r in flush)
    bbox = Rect(x=min_x, y=min_y, dx=max_x - min_x, dy=max_y - min_y)
    if sum(r.area() for r in flush) == bbox.area():
        return bbox
    return None


def _pack_region(region: Rect, items: Sequence[Item], placer_fn: _PlacerFn) -> list[Placed]:
    """Packs `items` (already in the caller's chosen order) into
    `region` by calling `placer_fn` on `region`'s own dimensions as if
    they were the whole deck, then translating every result back by
    `region`'s own offset -- every placement ends up inside `region`,
    trivially."""
    placed, _unplaced = placer_fn(region.dx, region.dy, items)
    if not placed:
        return []
    return [
        Placed(
            item=p.item,
            rect=Rect(x=p.rect.x + region.x, y=p.rect.y + region.y, dx=p.rect.dx, dy=p.rect.dy),
        )
        for p in placed
    ]


def _weight_capped(items: Sequence[Item], weight_budget: int) -> list[Item]:
    """R15-style greedy weight cap: `items` in their given order, kept
    while the running total stays within `weight_budget` (the first
    item is always kept, same convention as `layers.pack_bands`'s own
    per-layer weight cap)."""
    kept: list[Item] = []
    total = 0
    for item in items:
        if kept and total + item.weight > weight_budget:
            break
        kept.append(item)
        total += item.weight
    return kept


def _best_layer_for_region(
    pallet: Sequence[LayerPlan],
    region: Rect,
    sorted_pool: Sequence[Item],
    placer_fn: _PlacerFn,
    budget: Budget,
    *,
    kind: LayerKind,
) -> tuple[LayerPlan, list[Item]] | None:
    """R25 step 2's candidate selection: for each distinct case height
    among `sorted_pool` (tallest first), pack that height's items plus
    any shorter items as non-flush fillers into `region`; the candidate
    with the largest placed footprint area wins, ties broken by density
    desc then height desc (`max()` over `(area, density, height)`
    tuples, since every candidate's height here is already distinct by
    construction). `None` if no height yields anything `can_add`
    accepts.

    `sorted_pool` must already be sorted by `_height_major_sort_key`
    (every caller maintains this -- filtering a sorted list by a
    predicate preserves its order, so the one sort done when a pallet's
    continuation starts stays valid for every call made while draining
    it); each distinct height's "own items" and "shorter-item fillers"
    are then two plain slices of `sorted_pool`, not a fresh O(pool)
    scan per height (R25 perf).

    A height taller than the pallet's remaining usable height is
    skipped outright (no composition of that height's items could ever
    fit). A candidate that overflows the pallet's remaining weight
    budget is retried once with a weight-capped subset (R15 style,
    `layers.pack_bands`'s own convention); `can_add` itself is still
    the final arbiter (weight, height and crush -- support can never be
    the reason, since every placement is confined to `region`, which is
    100% supported by construction).
    """
    if not sorted_pool:
        return None
    remaining_h = budget.usable_h - sum(layer.height for layer in pallet)
    if remaining_h <= 0:
        return None
    remaining_w = budget.payload - sum(layer.weight() for layer in pallet)
    # C5 (§5.3): layer density must stay non-increasing bottom-up for
    # every normal layer -- `assign_first_fit` gets this structurally
    # for free (one globally density-sorted list, first-fit only ever
    # appends to a pallet's top), but a continuation layer is chosen by
    # footprint area, not density, so it must be checked explicitly here
    # or a wider-but-lighter continuation layer could land above a
    # denser one. Exempt for `kind == "top"`: top-only layers are
    # already exempt from the ordering (§5.3, same as the rest of the
    # solver) and always the terminal layer.
    max_density = density(pallet[-1]) if pallet and kind != "top" else None

    best_key: tuple[int, Fraction, int] | None = None
    best_layer: LayerPlan | None = None
    best_items: list[Item] = []

    def _build(items: Sequence[Item]) -> LayerPlan | None:
        placed = _pack_region(region, items, placer_fn)
        if not placed:
            return None
        # The actual tallest *placed* case may be shorter than `h` when
        # none of `h`'s own items fit the region but some shorter filler
        # did -- `height` (C3's flush definition) must reflect what was
        # really placed, never the group label it was built from.
        actual_height = max(p.item.dz for p in placed)
        return LayerPlan(kind=kind, height=actual_height, placements=tuple(placed))

    group_start = 0
    n = len(sorted_pool)
    while group_start < n:
        h = sorted_pool[group_start].dz
        group_end = group_start
        while group_end < n and sorted_pool[group_end].dz == h:
            group_end += 1
        if h > remaining_h:
            group_start = group_end
            continue

        ordered = sorted_pool[group_start : group_end + _MAX_LAYER_CANDIDATE_ITEMS]
        if group_end - group_start > _MAX_LAYER_CANDIDATE_ITEMS:
            # Even this height's own group overflows the cap -- keep
            # only its own (canonically ordered) items; any filler tail
            # is dropped for this one candidate (R25 perf, see the
            # module-level `_MAX_LAYER_CANDIDATE_ITEMS` comment).
            ordered = sorted_pool[group_start:group_end]
        layer = _build(ordered)
        if layer is not None:
            if layer.weight() > remaining_w:
                capped = _weight_capped(ordered, remaining_w)
                layer = _build(capped) if capped else None
                if layer is not None and layer.weight() > remaining_w:
                    layer = None

            if layer is not None and (max_density is None or density(layer) <= max_density):
                if can_add(pallet, layer, budget):
                    key = (layer.footprint_area(), density(layer), layer.height)
                    if best_key is None or key > best_key:
                        best_key = key
                        best_layer = layer
                        best_items = [p.item for p in layer.placements]

        group_start = group_end

    if best_layer is None:
        return None
    return best_layer, best_items


def _continue_pallet(
    pallet: list[LayerPlan], pool: list[Item], placer_fn: _PlacerFn, budget: Budget, *, kind: LayerKind
) -> list[Item]:
    """Appends as many `kind`-labelled layers to `pallet` (in place) as
    `_best_layer_for_region` can keep finding, each one packed into the
    support region computed fresh from `pallet`'s own new top layer
    after the previous append. Returns whatever of `pool` is left once
    nothing more fits, or the pallet can no longer be continued at all
    (R25 step 2's >300-flush/gap bailout)."""
    pool = sorted(pool, key=_height_major_sort_key)
    while pool:
        region = _support_region(pallet, budget)
        if region is None:
            break
        result = _best_layer_for_region(pallet, region, pool, placer_fn, budget, kind=kind)
        if result is None:
            break
        layer, placed_items = result
        pallet.append(layer)
        placed_ids = {id(it) for it in placed_items}
        pool = [it for it in pool if id(it) not in placed_ids]
    return pool


def _place_top_items(
    pallets: list[list[LayerPlan]], top_items: list[Item], placer_fn: _PlacerFn, budget: Budget
) -> list[list[LayerPlan]] | None:
    """R25 step 3: top-only remainder cases go last, one `kind="top"`
    layer per pallet (closing it -- `can_add` already refuses anything
    once a pallet's top is a top-only layer), first onto every
    already-open pallet that isn't closed yet, in order, then onto
    brand-new pallets for whatever's left. `None` if the pallet count
    would exceed `MAX_PALLETS`."""
    pool = sorted(top_items, key=_height_major_sort_key)

    for pallet in pallets:
        if not pool:
            break
        if pallet and pallet[-1].kind == "top":
            continue
        region = _support_region(pallet, budget)
        if region is None:
            continue
        result = _best_layer_for_region(pallet, region, pool, placer_fn, budget, kind="top")
        if result is None:
            continue
        layer, placed_items = result
        pallet.append(layer)
        placed_ids = {id(it) for it in placed_items}
        pool = [it for it in pool if id(it) not in placed_ids]

    while pool:
        new_pallet: list[LayerPlan] = []
        region = Rect(x=0, y=0, dx=budget.deck_l, dy=budget.deck_w)
        result = _best_layer_for_region(new_pallet, region, pool, placer_fn, budget, kind="top")
        if result is None:
            # R17/R15-style loud failure: a top-only case that cannot
            # even start a fresh, empty pallet alone is a bug upstream
            # (classification should have ruled it unplaceable already),
            # never a silently dropped case.
            sku_indices = sorted({it.sku_index for it in pool})
            raise AssertionError(
                f"stack_plan: top-only remainder (sku_index(es)={sku_indices}) cannot be placed "
                "even alone on a fresh, empty pallet -- it should have been ruled unplaceable upstream"
            )
        layer, placed_items = result
        new_pallet.append(layer)
        placed_ids = {id(it) for it in placed_items}
        pool = [it for it in pool if id(it) not in placed_ids]
        pallets.append(new_pallet)
        if len(pallets) > _plans.MAX_PALLETS:
            return None

    return pallets


def stack_plan(
    skus: Sequence[SkuLayer], qty: Sequence[int], budget: Budget, *, placer: str, top_only: Sequence[bool]
) -> list[list[LayerPlan]] | None:
    """R25: full (or R15-capped) layers built and first-fit assigned
    exactly as `plans.mixed_plan`/`plans.separate_plan` already do
    (`plans.assign_first_fit`, step 1); then every already-open pallet
    is continued bottom-up with the normal-stream remainder pool,
    support-region-aware (step 2), then new pallets opened for whatever
    is still left; finally the top-only remainder goes on last, also
    support-region-aware (step 3). `None` if the pallet count would
    exceed `MAX_PALLETS` at any stage (abandoned, same convention as
    every other plan in the portfolio).

    R21 perf: clears `stacking.py`'s flush-overlap pair cache first --
    see `plans.separate_plan`'s docstring for why.
    """
    clear_overlap_cache()
    placer_fn = PLACERS[placer]

    full_layers: list[LayerPlan] = []
    normal_items: list[Item] = []
    top_items: list[Item] = []

    for sku, q in zip(skus, qty, strict=True):
        is_top = top_only[sku.sku_index]
        n = _effective_full_count(sku, budget)
        full_count, rem = divmod(q, n)

        for _ in range(full_count):
            layer = _full_or_capped_layer(sku, budget)
            if is_top:
                layer = _as_top_only(layer)
            full_layers.append(layer)

        if rem:
            items = _remainder_items(sku, rem, is_top_only=is_top)
            (top_items if is_top else normal_items).extend(items)

    pallets = assign_first_fit(full_layers, budget)
    if pallets is None:
        return None

    for pallet in pallets:
        normal_items = _continue_pallet(pallet, normal_items, placer_fn, budget, kind="mixed")

    while normal_items:
        new_pallet: list[LayerPlan] = []
        normal_items = _continue_pallet(new_pallet, normal_items, placer_fn, budget, kind="mixed")
        if not new_pallet:
            sku_indices = sorted({it.sku_index for it in normal_items})
            raise AssertionError(
                f"stack_plan: remainder (sku_index(es)={sku_indices}) cannot be placed even alone "
                "on a fresh, empty pallet -- it should have been ruled unplaceable upstream"
            )
        pallets.append(new_pallet)
        if len(pallets) > _plans.MAX_PALLETS:
            return None

    if top_items:
        pallets = _place_top_items(pallets, top_items, placer_fn, budget)
        if pallets is None:
            return None

    return pallets
