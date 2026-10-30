"""Stacking rules for the mixed-pallet solver (task S3): flush support
(C3), overlap-proportional crush (C4), the combined per-layer admission
check `can_add`, and layer density (C5). Spec: C3, C4, C5, §5.3.

All geometry is integer micrometres, all weights integer milligrams
(slice 1's quantization, already applied by the time `LayerPlan`s reach
this module); no floats anywhere in the load-bearing math.
"""

import bisect
import math
from collections.abc import Sequence
from fractions import Fraction

from palletopt_solver.mixed.geom import Budget, LayerPlan, Placed

# R21 perf: `can_add` is probed many times against the same `pallet`
# stack (different candidate layers in a first-fit scan, or the same
# candidate against many pallets) and every probe's `crush_loads`/
# `support_ok` call recomputed every adjacent pair's `Rect.overlap`
# from scratch, even for `pallet` layer pairs that never change between
# probes -- 72% of plan time, profiled (controller's R21 note). The
# geometric relationship between two fixed `LayerPlan` objects (which
# of `upper`'s placements overlap which flush placements of `lower`,
# and by how much) never changes once both layers exist, so it is
# memoized by object identity. Keyed by `id()` (cheap, no new fields on
# the frozen/slotted `LayerPlan`); each entry also stores the two
# objects themselves so a lookup can confirm with `is` that the cached
# entry really is for this exact pair, not a stale hit from an id an
# earlier, now-collected object happened to reuse. `clear_overlap_cache`
# is called once per plan attempt (`separate_plan`/`mixed_plan` in
# `plans.py`) so cache entries -- and the strong references they hold,
# which would otherwise pin every layer's memory -- never outlive the
# plan that populated them.
_PairCacheEntry = tuple[LayerPlan, LayerPlan, tuple[tuple[int, tuple[tuple[int, int], ...]], ...]]
_OverlapGroups = tuple[tuple[int, tuple[tuple[int, int], ...]], ...]
_PAIR_CACHE: dict[tuple[int, int], _PairCacheEntry] = {}

# Task S9 (B7): a `LayerPlan`'s load-balance moments `(W, Mx, My)` --
# see `_layer_moments` -- are, like the R21 overlap-pair lists above,
# a pure function of that one (frozen, slotted) object's own
# placements, so they are memoized by identity with exactly the same
# guard (store the object alongside its cached value; a lookup only
# trusts a hit when `is` confirms it's for this exact object, not a
# stale hit from a collected object's reused `id()`). Cleared by the
# same `clear_overlap_cache()` call, for the same reason.
_MomentCacheEntry = tuple[LayerPlan, int, int, int]
_MOMENT_CACHE: dict[int, _MomentCacheEntry] = {}


def clear_overlap_cache() -> None:
    """R21 perf: drop every cached flush-overlap pair list, and (task
    S9, B7) every cached per-layer load-balance moment. Called once at
    the start of each plan attempt (never mid-plan), bounding both
    caches to one plan's own layer objects -- the same lifecycle the
    moment cache below needs for exactly the same reason (fresh
    `LayerPlan` objects per plan attempt, `id()` reuse across attempts
    once the old objects are collected)."""
    _PAIR_CACHE.clear()
    _MOMENT_CACHE.clear()


def _flush_overlap_groups(lower: LayerPlan, upper: LayerPlan) -> _OverlapGroups:
    """R21 perf: for each `upper` placement index with at least one
    nonzero-overlap flush placement in `lower`, `(upper_idx,
    ((lower_idx, overlap), ...))` in `lower.placements` order -- the
    same (`lower_idx`, overlap) pairs `support_ok` and `crush_loads`
    would each compute separately, computed once and shared. Memoized
    by `(id(lower), id(upper))`, see the module docstring above.

    R21 perf (pruning): a brute-force double loop over every `upper`
    placement x every flush placement of `lower` calls `Rect.overlap`
    for pairs that can never touch (cases in a layer never overlap each
    other, so two cases far apart in x cannot overlap regardless of y).
    `lower`'s flush rects are sorted once by `x`; for each `upper`
    placement, `bisect` narrows the candidate range to flush rects whose
    `x`-interval could possibly intersect the query's (using the flush
    set's own widest case as the left margin), and only those candidates
    pay for the exact (and still exact, no epsilon) `Rect.overlap` call.
    """
    key = (id(lower), id(upper))
    cached = _PAIR_CACHE.get(key)
    if cached is not None and cached[0] is lower and cached[1] is upper:
        return cached[2]

    flush_indices = [idx for idx, p in enumerate(lower.placements) if p.item.dz == lower.height]
    flush_sorted = sorted((lower.placements[idx].rect.x, idx) for idx in flush_indices)
    xs = [x for x, _ in flush_sorted]
    max_flush_dx = max((lower.placements[idx].rect.dx for idx in flush_indices), default=0)

    groups: list[tuple[int, tuple[tuple[int, int], ...]]] = []
    for u_idx, placed in enumerate(upper.placements):
        ur = placed.rect
        left = bisect.bisect_left(xs, ur.x - max_flush_dx)
        right = bisect.bisect_left(xs, ur.x + ur.dx)
        pairs = []
        for i in range(left, right):
            _x, lower_idx = flush_sorted[i]
            rect = lower.placements[lower_idx].rect
            if rect.x + rect.dx <= ur.x:
                continue
            overlap = ur.overlap(rect)
            if overlap > 0:
                pairs.append((lower_idx, overlap))
        if pairs:
            groups.append((u_idx, tuple(pairs)))
    result = tuple(groups)
    _PAIR_CACHE[key] = (lower, upper, result)
    return result


def support_ok(lower: LayerPlan, upper: LayerPlan, min_support_ppm: int) -> bool:
    """§5.3 / C3: every placement of `upper` must have at least
    `min_support_ppm` parts-per-million of its footprint over the flush
    (top-of-layer) cases of `lower`. Exact integer comparison:
    `Sum overlap x 1_000_000 >= min_support_ppm x area`. R21 perf: uses
    the shared `_flush_overlap_groups` memoized pair list instead of
    its own fresh nested overlap loop."""
    overlap_by_upper = dict(_flush_overlap_groups(lower, upper))
    for u_idx, placed in enumerate(upper.placements):
        area = placed.rect.area()
        total_overlap = sum(o for _, o in overlap_by_upper.get(u_idx, ()))
        if total_overlap * 1_000_000 < min_support_ppm * area:
            return False
    return True


def _tie_break_key(placed: Placed) -> tuple[int, int]:
    """Ties among flush recipients: lowest rect.y, then lowest rect.x."""
    return (placed.rect.y, placed.rect.x)


def _largest_overlap_idx(overlaps: list[tuple[int, int]], placements: tuple[Placed, ...]) -> int:
    """The recipient with the largest overlap; ties lowest rect.y then x."""

    def key(entry: tuple[int, int]) -> tuple[int, int, int]:
        idx, overlap = entry
        y, x = _tie_break_key(placements[idx])
        return (overlap, -y, -x)

    return max(overlaps, key=key)[0]


def crush_loads(layers: Sequence[LayerPlan]) -> list[list[int]]:
    """§5.3 / C4: top-down overlap-proportional load transfer.

    `layers` is bottom-to-top. Returns one list per layer, parallel to
    that layer's `placements`, giving the integer mg resting on each
    case. The top layer's cases carry 0. Each case c passes
    `T(c) = weight(c) + load(c)` down to the flush cases f of the layer
    below it, in proportion to `area(c ∩ f)`; non-flush cases receive
    nothing. The division is exact-rational apportionment done in
    integer mg: floor division per recipient, with the leftover
    remainder (if any) given entirely to the recipient with the largest
    overlap (ties lowest rect.y then rect.x) — so each case's `T(c)` is
    conserved exactly across its recipients.
    """
    n = len(layers)
    loads: list[list[int]] = [[0] * len(layer.placements) for layer in layers]
    if n == 0:
        return loads

    for i in range(n - 1, 0, -1):
        upper = layers[i]
        upper_loads = loads[i]
        lower = layers[i - 1]
        lower_loads = loads[i - 1]
        groups = dict(_flush_overlap_groups(lower, upper))

        for upper_idx, placed in enumerate(upper.placements):
            total = placed.item.weight + upper_loads[upper_idx]
            if total == 0:
                continue
            overlaps = groups.get(upper_idx)
            if not overlaps:
                # Nothing flush under this case to carry its load; there is
                # nowhere conservative to put it (support_ok, enforced
                # separately by can_add, is what rules this case out).
                continue
            overlap_sum = sum(o for _, o in overlaps)
            allocated = 0
            for idx, overlap in overlaps:
                share = (total * overlap) // overlap_sum
                lower_loads[idx] += share
                allocated += share
            remainder = total - allocated
            if remainder:
                best_idx = _largest_overlap_idx(list(overlaps), lower.placements)
                lower_loads[best_idx] += remainder

    return loads


def density(layer: LayerPlan) -> Fraction:
    """§5.3 / C5: layer weight ÷ Σ footprint area of its cases, as an
    exact `Fraction` (never a float — density comparisons drive layer
    ordering and must be exact)."""
    return Fraction(layer.weight(), layer.footprint_area())


def _layer_moments(layer: LayerPlan) -> tuple[int, int, int]:
    """Task S9 (B4/B7): one layer's own contribution to the load's
    centre-of-gravity moments, integer mg and mg*µm: `(W, Mx, My)` with
    `W = Σ wᵢ`, `Mx = Σ wᵢ·(2xᵢ + dxᵢ)`, `My = Σ wᵢ·(2yᵢ + dyᵢ)` over this
    layer's own placements (the `2x + dx` form is twice the case centre,
    kept as an integer rather than dividing by 2 early — see
    `cog_within_limit`'s docstring for how the doubling cancels out
    exactly in the limit comparison). Memoized by identity (B7), the
    same guard `_flush_overlap_groups` uses above."""
    key = id(layer)
    cached = _MOMENT_CACHE.get(key)
    if cached is not None and cached[0] is layer:
        return cached[1], cached[2], cached[3]

    w = mx = my = 0
    for placed in layer.placements:
        weight = placed.item.weight
        w += weight
        mx += weight * (2 * placed.rect.x + placed.rect.dx)
        my += weight * (2 * placed.rect.y + placed.rect.dy)
    _MOMENT_CACHE[key] = (layer, w, mx, my)
    return w, mx, my


def stack_moments(stack: Sequence[LayerPlan]) -> tuple[int, int, int]:
    """Task S9 (B1/B4): the whole stack's `(W, Mx, My)` — each layer's
    own memoized moments (`_layer_moments`), summed. The pallet's own
    weight is excluded (spec B1: it is centred and doesn't move the
    offset), so this is deliberately just the layers, not the pallet."""
    w = mx = my = 0
    for layer in stack:
        lw, lmx, lmy = _layer_moments(layer)
        w += lw
        mx += lmx
        my += lmy
    return w, mx, my


def cog_within_limit(stack: Sequence[LayerPlan], limit_um: int, budget: Budget) -> bool:
    """Task S9 (B4): exact integer test, no floats, no square root. With
    `W, Mx, My = stack_moments(stack)` and `Lx = budget.deck_l`, `Ly =
    budget.deck_w` (the deck's full length/width in µm — "the deck
    centre doubled", spec B4's own phrasing, since `Mx`/`My` above are
    themselves already twice the weighted centroid):

        (Mx - W·Lx)² + (My - W·Ly)² <= (2·W·L)²

    Algebraically, `Mx - W·Lx = 2·W·(mean_x - Lx/2)` is twice the load's
    x-offset from the deck centre times `W`, so squaring and summing
    both axes gives `4·W²·offset²` on the left against `4·W²·L²` on the
    right — the inequality is exactly `offset <= L`, computed without
    ever representing `offset` itself (which is generally irrational in
    µm) as anything but a provably-equivalent integer comparison. A
    stack with zero total weight (no placements at all) is vacuously
    within any limit.
    """
    w, mx, my = stack_moments(stack)
    if w == 0:
        return True
    dx = mx - w * budget.deck_l
    dy = my - w * budget.deck_w
    return dx * dx + dy * dy <= (2 * w * limit_um) ** 2


def cog_offset_mm(stack: Sequence[LayerPlan], budget: Budget) -> float:
    """Task S9 (B1/B6): the load's centre-of-gravity horizontal offset
    from the deck centre, in mm, for display (`PalletBuild.cog_offset_mm`).
    Unlike `cog_within_limit`, this needs the actual distance (a square
    root), so it is the one place in this module that isn't pure integer
    arithmetic — the admission check above never calls this, and never
    needs to. A stack with zero total weight has offset 0 (spec B1: "a
    build with no placements has offset 0")."""
    w, mx, my = stack_moments(stack)
    if w == 0:
        return 0.0
    dx = mx - w * budget.deck_l
    dy = my - w * budget.deck_w
    offset_um = math.sqrt(dx * dx + dy * dy) / (2 * w)
    return offset_um / 1000


def can_add(pallet: Sequence[LayerPlan], layer: LayerPlan, budget: Budget) -> bool:
    """Combined admission check for adding `layer` on top of `pallet`
    (bottom-to-top so far): cumulative height within `usable_h`, total
    weight within `payload`, support against the current top (the deck
    supports layer 0 fully), crush within every placed case's SKU limit
    on the would-be stack, refusal once the pallet's top is a top-only
    layer (closed pallet), and (task S9, B2/B3) the load-balance limit
    when one is set — checked only once the pallet is non-empty (spec
    B3: a single layer on an empty pallet is always accepted, so the
    R15 "layer can't start a fresh pallet" guard never fires because of
    balance)."""
    if pallet and pallet[-1].kind == "top":
        return False

    cumulative_height = sum(placed.height for placed in pallet) + layer.height
    if cumulative_height > budget.usable_h:
        return False

    total_weight = sum(placed.weight() for placed in pallet) + layer.weight()
    if total_weight > budget.payload:
        return False

    if pallet:
        if not support_ok(pallet[-1], layer, budget.min_support_ppm):
            return False
    # else: pallet is empty, layer is layer 0 — the deck supports it fully.

    if pallet and budget.max_cog_um is not None:
        if not cog_within_limit([*pallet, layer], budget.max_cog_um, budget):
            return False

    stack = [*pallet, layer]
    stack_loads = crush_loads(stack)
    for stack_layer, layer_loads in zip(stack, stack_loads, strict=True):
        for placed, load in zip(stack_layer.placements, layer_loads, strict=True):
            limit = budget.crush_limit[placed.item.sku_index]
            if limit is not None and load > limit:
                return False

    return True
