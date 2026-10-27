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

R28 (task S7-F1, controller ruling on S7's criterion-8 NEEDS_CONTEXT):
bounds this module's own per-call work deterministically (never with a
wall-clock budget) so the stack plans stay cheap on large orders while
keeping the order-8/golden quality wins. `_select_height_groups`
(step 1) caps `_best_layer_for_region` to at most `STACK_MAX_HEIGHTS`
distinct case heights per continuation call -- the ones with the
largest total remaining footprint area, after dropping any group whose
height can't fit the remaining usable height or whose items can't fit
the region at all. `_pallet_exhausted`/`_pool_min_*` (step 2) skip a
pallet, or a region, that plainly has no room for the pool's own
smallest remaining item, before paying for a `_support_region` scan or
a placer call. `plans.py`'s `run_portfolio` (step 3) gates the stack
plans out of the portfolio entirely above
`limits.STACK_MAX_REMAINDER_CASES` remainder cases, and (step 4)
submits them to the executor first.

R36 (task S8, controller ruling on a real-GPU ego-lite check of S7/R28's
output): a region-packed layer, placed by `placer_fn` at `region`'s own
(0, 0) corner, was left there uncentred -- stacked on an off-centre
support region, every continuation layer in a build leans the same
way, visibly a "staircase" toward one edge. `_pack_region` now
translates every placed layer by `_centre_shift`
(`_axis_centre_shift`, per axis) so it lands as close as possible to
the deck centre while staying fully inside `region` -- support stays
100% by construction (the shifted bbox never leaves `region`, which
was already fully supported), and `can_add`'s height/weight/crush
checks are unaffected by the footprint area or weight, only by exactly
which placements fall under which flush cases, so a changed crush-load
split is possible (and is checked for exactly like any other candidate,
nothing new) but support can still never be the reason a layer is
rejected.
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
# placer call is the height-group's own items, plus up to this many
# filler items appended after them (already ordered "biggest/heaviest/
# tallest first") -- not the whole list capped at this many: a group
# with, say, 70 of its own items plus this cap's 80 fillers offers the
# placer ~150 candidates, not <= 80 (S7-M2). When a group's own items
# already exceed this cap, no filler is appended at all (see the
# overflow branch below, which keeps only the group's own items) --
# since a region's area bounds how many cases can ever land in it
# regardless of how many more candidates are offered beyond that, this
# sacrifices a little optimality on extreme filler-choice ties for a
# bounded worst case, never correctness: `stack_plan` is one of several
# portfolio plans, so a less-than-maximal fill here can never make the
# *portfolio's* chosen result worse than before this task.
_MAX_LAYER_CANDIDATE_ITEMS = 80

# R28 step 1 (task S7-F1, controller ruling on S7's criterion-8
# NEEDS_CONTEXT): `_best_layer_for_region` tries at most this many
# distinct case heights per continuation call -- the
# `STACK_MAX_HEIGHTS` height groups with the largest total remaining
# footprint area, see `_select_height_groups`. An instance with many
# distinct remainder heights (e.g. 150 SKUs -> up to 116 distinct
# heights, measured) previously drove one expensive placer call
# (`_build`, capped at `_MAX_LAYER_CANDIDATE_ITEMS` candidates each)
# per distinct height, per continuation step -- this bounds the number
# of such calls independently of how many distinct heights the
# remainder pool actually has. Within R28 step 7's tuning range
# [3, 10]; 6 is what the task's own measurements kept -- see
# task-S7-F1-report.md.
STACK_MAX_HEIGHTS = 6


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


def _pack_region(region: Rect, items: Sequence[Item], placer_fn: _PlacerFn, budget: Budget) -> list[Placed]:
    """Packs `items` (already in the caller's chosen order) into
    `region` by calling `placer_fn` on `region`'s own dimensions as if
    they were the whole deck, then translating every result back by
    `region`'s own offset plus the R36 centring shift (`_centre_shift`)
    -- every placement ends up inside `region` as close as possible to
    the deck centre, never just plastered at the region's own (0, 0)
    corner (the controller's "staircase leaning to the back" finding)."""
    placed, _unplaced = placer_fn(region.dx, region.dy, items)
    if not placed:
        return []
    shift_x, shift_y = _centre_shift(placed, region, budget)
    return [
        Placed(
            item=p.item,
            rect=Rect(
                x=p.rect.x + region.x + shift_x,
                y=p.rect.y + region.y + shift_y,
                dx=p.rect.dx,
                dy=p.rect.dy,
            ),
        )
        for p in placed
    ]


def _fits_region(item: Item, region: Rect) -> bool:
    """R28 step 1 prefilter: does `item` fit `region` at all (its
    already-fixed harvested orientation, no further rotation tried
    here -- the placer itself tries both in-plane turns)."""
    return item.dx <= region.dx and item.dy <= region.dy


def _axis_centre_shift(
    min_local: int, max_local: int, region_off: int, region_dim: int, deck_dim: int
) -> int:
    """R36 (task S8, controller finding: the order-8 B1 "staircase"
    leaning to the back): the per-axis translation, in region-local
    coordinates (i.e. before `region_off` is added), that moves the
    bbox `[min_local, max_local]` as close as possible to the deck's
    own centre (`deck_dim / 2`, once placed inside the region at
    `region_off`) while keeping the whole bbox inside the region --
    clamped to `[-min_local, region_dim - max_local]`, the exact range
    that keeps `min_local + shift >= 0` and `max_local + shift <=
    region_dim`.

    A fractional ideal shift (the deck/region dimensions and the
    bbox's own extent needn't make the exact centring offset a whole
    micrometre -- in practice this never happens for real harvested
    geometry, which is always a whole-mm multiple and so always even,
    but the function is written to be correct regardless) rounds to
    the nearest whole micrometre; an exact half-micrometre tie breaks
    toward whichever whole-micrometre candidate sits nearer the clamp
    window's own midpoint `(lo + hi) / 2` -- the region's own
    interior -- never a fixed direction.
    """
    bbox_dim = max_local - min_local
    lo = -min_local
    hi = region_dim - max_local
    ideal = Fraction(deck_dim - bbox_dim, 2) - region_off - min_local
    if ideal <= lo:
        return lo
    if ideal >= hi:
        return hi
    floor_v = ideal.numerator // ideal.denominator
    frac = ideal - floor_v
    if frac == 0:
        return floor_v
    ceil_v = floor_v + 1
    if frac < Fraction(1, 2):
        return floor_v
    if frac > Fraction(1, 2):
        return ceil_v
    mid = Fraction(lo + hi, 2)
    tie_point = Fraction(2 * floor_v + 1, 2)
    if mid > tie_point:
        return ceil_v
    return floor_v


def _centre_shift(placed: Sequence[Placed], region: Rect, budget: Budget) -> tuple[int, int]:
    """R36: the `(shift_x, shift_y)` to add to every placement in
    `placed` (still in region-local coordinates, i.e. before
    `region.x`/`region.y` are added) so the layer's placements end up
    as close as possible to the deck centre while staying fully inside
    `region` -- support stays 100% by construction, since the whole
    bbox never leaves `region`, which is already fully supported."""
    min_x = min(p.rect.x for p in placed)
    min_y = min(p.rect.y for p in placed)
    max_x = max(p.rect.x + p.rect.dx for p in placed)
    max_y = max(p.rect.y + p.rect.dy for p in placed)
    shift_x = _axis_centre_shift(min_x, max_x, region.x, region.dx, budget.deck_l)
    shift_y = _axis_centre_shift(min_y, max_y, region.y, region.dy, budget.deck_w)
    return shift_x, shift_y


def _select_height_groups(
    sorted_pool: Sequence[Item], region: Rect, remaining_h: int
) -> list[tuple[int, int, int]]:
    """R28 step 1: at most `STACK_MAX_HEIGHTS` distinct-height groups
    from `sorted_pool` (already sorted by `_height_major_sort_key`,
    tallest first) -- each returned as `(height, start, end)` slice
    bounds into `sorted_pool`. A group is dropped outright (never
    scored, never counted against the cap) when its height exceeds
    `remaining_h`, or when none of its items fits `region`
    (`_fits_region`; the rule is "none", not "every" -- one fitting
    item is enough for the whole group to survive). Among the
    survivors, only the `STACK_MAX_HEIGHTS` with the largest total
    footprint area (`sum(dx * dy)`) are kept, ties broken by height
    desc. The result is returned in `sorted_pool`'s own order
    (tallest-group-first), not area-ranked order, so callers keep
    today's tallest-first candidate-building convention.
    """
    groups: list[tuple[int, int, int]] = []
    n = len(sorted_pool)
    start = 0
    while start < n:
        h = sorted_pool[start].dz
        end = start
        while end < n and sorted_pool[end].dz == h:
            end += 1
        if h <= remaining_h and any(_fits_region(it, region) for it in sorted_pool[start:end]):
            groups.append((h, start, end))
        start = end

    if len(groups) <= STACK_MAX_HEIGHTS:
        return groups

    def _group_area(group: tuple[int, int, int]) -> int:
        _h, s, e = group
        return sum(it.dx * it.dy for it in sorted_pool[s:e])

    ranked = sorted(groups, key=lambda g: (-_group_area(g), -g[0]))
    kept_heights = {h for h, _s, _e in ranked[:STACK_MAX_HEIGHTS]}
    return [g for g in groups if g[0] in kept_heights]


def _pool_min_height(pool: Sequence[Item]) -> int:
    """R28 step 2: `pool` is sorted by `_height_major_sort_key` (`dz`
    descending), so its minimum height is simply its last element's --
    O(1), never a fresh scan."""
    return pool[-1].dz


def _pool_min_weight(pool: Sequence[Item]) -> int:
    """R28 step 2: `pool` isn't weight-sorted, so this scans it once."""
    return min(it.weight for it in pool)


def _pool_min_footprint(pool: Sequence[Item]) -> int:
    """R28 step 2: `pool` isn't footprint-sorted, so this scans it once."""
    return min(it.dx * it.dy for it in pool)


def _pallet_exhausted(
    pallet: Sequence[LayerPlan], budget: Budget, *, min_height: int, min_weight: int
) -> bool:
    """R28 step 2 cheap skip: `True` when this pallet's remaining
    usable height is smaller than the pool's shortest remaining item,
    or its remaining payload is smaller than the pool's lightest
    remaining item -- in either case nothing in the pool could ever be
    added, so `_support_region` need not even be computed. `False` for
    an empty pallet with room (the normal starting state)."""
    remaining_h = budget.usable_h - sum(layer.height for layer in pallet)
    if remaining_h < min_height:
        return True
    remaining_w = budget.payload - sum(layer.weight() for layer in pallet)
    return remaining_w < min_weight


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
        placed = _pack_region(region, items, placer_fn, budget)
        if not placed:
            return None
        # The actual tallest *placed* case may be shorter than `h` when
        # none of `h`'s own items fit the region but some shorter filler
        # did -- `height` (C3's flush definition) must reflect what was
        # really placed, never the group label it was built from.
        actual_height = max(p.item.dz for p in placed)
        return LayerPlan(kind=kind, height=actual_height, placements=tuple(placed))

    for _h, group_start, group_end in _select_height_groups(sorted_pool, region, remaining_h):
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
    (R25 step 2's >300-flush/gap bailout).

    R28 step 2: before computing a region, this bails out early when
    `pallet`'s remaining usable height/payload is already too small
    for the pool's own shortest/lightest remaining item
    (`_pallet_exhausted`); once a region is computed, a region smaller
    than the pool's smallest remaining footprint is skipped the same
    way. The three minima are recomputed on the (monotonically
    shrinking) sorted pool after every placement -- measured cheap
    next to a placer call, so no incremental bookkeeping is needed.
    """
    pool = sorted(pool, key=_height_major_sort_key)
    while pool:
        min_height = _pool_min_height(pool)
        min_weight = _pool_min_weight(pool)
        if _pallet_exhausted(pallet, budget, min_height=min_height, min_weight=min_weight):
            break
        region = _support_region(pallet, budget)
        if region is None:
            break
        if region.area() < _pool_min_footprint(pool):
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
        # R28 step 2: same cheap skips as `_continue_pallet` -- across
        # up to `MAX_PALLETS` already-open pallets, this avoids a
        # `_support_region` scan (and, for most, a wasted placer call)
        # for every pallet that plainly has no room left.
        if _pallet_exhausted(
            pallet, budget, min_height=_pool_min_height(pool), min_weight=_pool_min_weight(pool)
        ):
            continue
        region = _support_region(pallet, budget)
        if region is None:
            continue
        if region.area() < _pool_min_footprint(pool):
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
