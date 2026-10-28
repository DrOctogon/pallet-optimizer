"""Separate and mixed pallet plans, assignment and portfolio selection
for the mixed-pallet solver (task S4). Spec: §5.1 steps 4-5, §5.3, §5.4,
C2, C5, C6, C7.

## Deviation flagged for the controller (NEEDS_CONTEXT)

The "Interfaces fixed up front" section fixes `separate_plan`,
`mixed_plan` and `run_portfolio`'s signatures as `(skus, qty, budget,
...)`. Neither `Budget` (`geom.py`, task C1) nor `SkuLayer` carries which
SKU is top-only -- `Budget` has `crush_limit` (a `sku_index`-indexed
tuple) but nothing equivalent for top-only. Spec §5.1 step 4 requires
splitting remainder cases into "normal and top-only streams" and §5.4
sets `k = 1` for top-only SKUs, so this module cannot be correct without
knowing which SKUs are top-only.

Resolution taken here (flagged, not a quiet guess): every function that
needs it gains one additional keyword-only parameter, `top_only:
Sequence[bool]`, sized and indexed exactly like `budget.crush_limit`
(one entry per SKU in the *original* request order, by `sku_index` --
not by position in the possibly-filtered `skus`/`qty` sequences). This
mirrors `crush_limit`'s own existing convention as closely as possible.
It is additive (every documented parameter keeps its position and
meaning) but it is still a signature change, so S5 (not yet written)
needs this noted before it calls into `plans.py`. The clean long-term
fix is almost certainly a `top_only` field on `Budget` itself, but that
dataclass is frozen/owned by task C1 and is not this task's file to
edit while it is under review.
"""

from collections.abc import Sequence
from concurrent.futures import Executor
from dataclasses import replace
from fractions import Fraction
from itertools import repeat

from palletopt_solver.mixed.geom import Budget, Item, LayerPlan, SkuLayer
from palletopt_solver.mixed.layers import full_layer, height_bands, pack_bands, partial_layer
from palletopt_solver.mixed.limits import (
    MAX_PALLETS,
    STACK_MAX_REMAINDER_CASES,
    MixedLimitError,
    all_plans_abandoned_message,
)
from palletopt_solver.mixed.stacking import can_add, clear_overlap_cache, cog_within_limit, density

PLAN_ORDER = (
    "separate",
    "mixed/extreme_point/0.15",
    "mixed/max_rects/0.15",
    "mixed/extreme_point/0",
    "mixed/max_rects/0",
    # R25 (task S7): support-aware plans, appended at the END so an exact
    # score tie with an earlier plan keeps today's choice unchanged.
    "stack/extreme_point",
    "stack/max_rects",
)

_KIND_RANK = {"full": 0, "partial": 1, "mixed": 2}


def _as_top_only(layer: LayerPlan) -> LayerPlan:
    """Relabel a layer (and every one of its items) as the top-only
    `kind` (spec §5.3/§5.4): `full_layer`/`partial_layer` don't know a
    SKU's top-only flag (see the module deviation note), so the plan
    functions apply it after the fact."""
    placements = tuple(replace(p, item=replace(p.item, top_only=True)) for p in layer.placements)
    return LayerPlan(kind="top", height=layer.height, placements=placements)


def _effective_full_count(sku: SkuLayer, budget: Budget) -> int:
    """R15 (S4-C1): the case count of this SKU's *working* full layer.

    `skulayer.py`'s `TOO_HEAVY` check only rules out a single case
    heavier than `budget.payload`; it says nothing about a full layer's
    total weight (`sku.n * sku.weight`), which can still exceed the
    pallet's payload. When it does, the working layer is capped to
    `m = floor(payload / weight)` cases (`>= 1`, since a single case
    over payload was already ruled out upstream) and used in place of
    the full layer everywhere a full layer would otherwise be built.
    """
    if sku.n * sku.weight <= budget.payload:
        return sku.n
    m = budget.payload // sku.weight
    assert m >= 1, "a single case heavier than payload should be TOO_HEAVY upstream, not reach plans.py"
    return m


def _full_or_capped_layer(sku: SkuLayer, budget: Budget) -> LayerPlan:
    """R15: `full_layer` when the SKU's real full layer fits the
    payload, else a `partial_layer` of `_effective_full_count` cases
    (`kind = \"partial\"`), the nearest-centre subset of the full layer's
    own rects, used in its place.
    """
    n_eff = _effective_full_count(sku, budget)
    if n_eff == sku.n:
        return full_layer(sku, budget.deck_l, budget.deck_w)
    return partial_layer(sku, n_eff, budget.deck_l, budget.deck_w)


def _remainder_pool_size(skus: Sequence[SkuLayer], qty: Sequence[int], budget: Budget) -> int:
    """R28 step 3's gate input: the total remainder-pool case count
    (normal and top-only streams combined) once every placeable SKU's
    full (or R15-capped) layers are peeled off -- `q % n_eff` summed
    over every SKU, the same arithmetic `separate_plan`/`mixed_plan`/
    `stack_plan` each already do per SKU to find their own `rem`, just
    totalled here before any plan actually runs. Pure, O(SKUs),
    independent of `top_only` (both streams count toward the gate)."""
    return sum(q % _effective_full_count(sku, budget) for sku, q in zip(skus, qty, strict=True))


def _k_for_sku(sku: SkuLayer, budget: Budget, *, is_top_only: bool, n_eff: int) -> int:
    """§5.4: `k = min(k_h, k_w, k_c)`, `k = 1` for top-only SKUs. `k_w`
    is computed against `n_eff` (R15: the *working* layer's case count,
    capped below `sku.n` when the real full layer would be too heavy),
    never `sku.n` directly -- a capped layer already consumes the whole
    payload by construction, so this always yields `k_w == 1` for a
    capped SKU, never a silent double-up."""
    if is_top_only:
        return 1
    k_h = budget.usable_h // sku.dz
    k_w = budget.payload // (n_eff * sku.weight)
    crush_limit = budget.crush_limit[sku.sku_index]
    k_c = (crush_limit // sku.weight) + 1 if crush_limit is not None else k_h + k_w + 1
    return max(1, min(k_h, k_w, k_c))


def _column_k_respecting_balance(sku: SkuLayer, budget: Budget, *, is_top_only: bool, n_eff: int) -> int:
    """Task S9 (B3): `_k_for_sku`'s own value, capped to 1 when this
    SKU's working full (or R15-capped) layer already breaches the
    balance limit on its own. Stacking any number (>= 1) of byte-
    identical copies of the same layer leaves the cumulative CoG
    offset-to-limit comparison exactly unchanged: with `W, Mx, My` for
    one copy, `n` copies give `n*W, n*Mx, n*My`, and B4's test
    `(Mx-W*Lx)^2+(My-W*Ly)^2 <= (2*W*L)^2` scales both sides by `n^2`,
    which cancels -- so if one copy alone is already over the limit,
    every column of >= 2 copies is too, and `can_add`'s B3 guard (which
    only ever runs once the pallet is non-empty) would refuse the
    second one. `separate_plan`'s homogeneous-column fast path builds
    the whole `k`-layer column directly, without calling `can_add` per
    layer the way `assign_first_fit` does for every other plan, so this
    stands in for that missing call -- cheaply, since it only needs one
    representative layer, not the whole column. A no-op (`k` unchanged)
    when `budget.max_cog_um` is `None` (spec B2: no limit is the
    identity) or `k` is already 1."""
    k = _k_for_sku(sku, budget, is_top_only=is_top_only, n_eff=n_eff)
    if k <= 1 or budget.max_cog_um is None:
        return k
    probe = _full_or_capped_layer(sku, budget)
    if not cog_within_limit([probe], budget.max_cog_um, budget):
        return 1
    return k


def separate_plan(
    skus: Sequence[SkuLayer], qty: Sequence[int], budget: Budget, *, top_only: Sequence[bool]
) -> list[list[LayerPlan]] | None:
    """§5.4: each placeable SKU gets its own dedicated pallets, in input
    order. Identical full (or R15-capped) layers stack in columns of
    `k`; the remainder becomes one partial layer, placed on the last
    such pallet if `can_add` passes, else a new pallet. `None` if the
    total pallet count would exceed `MAX_PALLETS` (abandoned).

    R21 perf: clears `stacking.py`'s flush-overlap pair cache first --
    this plan's `LayerPlan` objects are all freshly built here, so any
    cache entries from an earlier plan attempt must not survive into
    this one (see `clear_overlap_cache`'s docstring).
    """
    clear_overlap_cache()
    pallets: list[list[LayerPlan]] = []
    for sku, q in zip(skus, qty, strict=True):
        is_top = top_only[sku.sku_index]
        n = _effective_full_count(sku, budget)
        full = q // n
        rem = q % n
        k = _column_k_respecting_balance(sku, budget, is_top_only=is_top, n_eff=n)

        whole_pallets, leftover_full = divmod(full, k)
        for _ in range(whole_pallets):
            layer = _full_or_capped_layer(sku, budget)
            if is_top:
                layer = _as_top_only(layer)
            pallets.append([layer for _ in range(k)])

        last: list[LayerPlan] = []
        for _ in range(leftover_full):
            layer = _full_or_capped_layer(sku, budget)
            if is_top:
                layer = _as_top_only(layer)
            last.append(layer)

        if rem:
            partial = partial_layer(sku, rem, budget.deck_l, budget.deck_w)
            if is_top:
                partial = _as_top_only(partial)
            if last and can_add(last, partial, budget):
                last.append(partial)
            elif last:
                pallets.append(last)
                last = [partial]
            else:
                last = [partial]

        if last:
            pallets.append(last)

        if len(pallets) > MAX_PALLETS:
            return None

    return pallets


def _remainder_items(sku: SkuLayer, rem: int, *, is_top_only: bool) -> list[Item]:
    base = sku.rects[0]
    return [
        Item(
            key=i,
            sku_index=sku.sku_index,
            dx=base.dx,
            dy=base.dy,
            dz=sku.dz,
            weight=sku.weight,
            top_only=is_top_only,
        )
        for i in range(rem)
    ]


def mixed_plan(
    skus: Sequence[SkuLayer],
    qty: Sequence[int],
    budget: Budget,
    *,
    placer: str,
    tol_ppm: int,
    top_only: Sequence[bool],
) -> list[list[LayerPlan]] | None:
    """§5.1 step 4: full (or R15-capped) layers as slabs; remainders
    pooled, split into normal and top-only streams, each height-banded
    and packed; every layer then ordered and first-fit assigned (§5.3).

    R21 perf: clears `stacking.py`'s flush-overlap pair cache first --
    see `separate_plan`'s docstring for why.
    """
    clear_overlap_cache()
    all_layers: list[LayerPlan] = []
    normal_items: list[Item] = []
    top_items: list[Item] = []

    for sku, q in zip(skus, qty, strict=True):
        is_top = top_only[sku.sku_index]
        n = _effective_full_count(sku, budget)
        full = q // n
        rem = q % n

        for _ in range(full):
            layer = _full_or_capped_layer(sku, budget)
            if is_top:
                layer = _as_top_only(layer)
            all_layers.append(layer)

        if rem:
            items = _remainder_items(sku, rem, is_top_only=is_top)
            (top_items if is_top else normal_items).extend(items)

    if normal_items:
        all_layers.extend(pack_bands(height_bands(normal_items, tol_ppm), placer, budget, kind="mixed"))
    if top_items:
        all_layers.extend(pack_bands(height_bands(top_items, tol_ppm), placer, budget, kind="top"))

    return assign_first_fit(all_layers, budget)


def _layer_sort_key(layer: LayerPlan) -> tuple[Fraction, int, int]:
    first_sku = layer.placements[0].item.sku_index if layer.placements else 0
    return (-density(layer), _KIND_RANK.get(layer.kind, 99), first_sku)


def assign_first_fit(layers: Sequence[LayerPlan], budget: Budget) -> list[list[LayerPlan]] | None:
    """§5.3: normal layers (density desc, then kind full/partial/mixed,
    then the first placement's SKU order) go first-fit onto the first
    open pallet that passes `can_add`, else a new pallet. Top-only
    layers (`kind == "top"`) go in a second pass, sorted the same way
    among themselves, onto the first open pallet whose top isn't already
    a top-only layer and that passes `can_add`; a pallet that receives a
    top-only layer is closed. `None` if the pallet count would exceed
    `MAX_PALLETS` (abandoned).

    R15: `can_add` is checked for every placement, including a layer
    that would open a brand-new, still-empty pallet -- a layer that
    cannot even start a fresh pallet on its own is a bug upstream (the
    layer itself should already have been capped to the payload), never
    a silently-emitted invalid pallet.
    """
    normal = sorted((layer for layer in layers if layer.kind != "top"), key=_layer_sort_key)
    topped = sorted((layer for layer in layers if layer.kind == "top"), key=_layer_sort_key)

    pallets: list[list[LayerPlan]] = []

    def _place(layer: LayerPlan) -> bool:
        for pallet in pallets:
            if can_add(pallet, layer, budget):
                pallet.append(layer)
                return True
        if not can_add([], layer, budget):
            sku_indices = sorted({p.item.sku_index for p in layer.placements})
            raise AssertionError(
                f"layer (kind={layer.kind!r}, sku_index(es)={sku_indices}) cannot be placed even "
                "alone on a fresh, empty pallet -- it should have been capped to the payload upstream"
            )
        pallets.append([layer])
        return len(pallets) <= MAX_PALLETS

    for layer in normal:
        if not _place(layer):
            return None
    for layer in topped:
        if not _place(layer):
            return None

    return pallets


def _mixed_layer_count(pallets: Sequence[Sequence[LayerPlan]]) -> int:
    return sum(1 for pallet in pallets for layer in pallet if layer.kind == "mixed")


def _volume_used_frac(pallets: Sequence[Sequence[LayerPlan]], budget: Budget) -> Fraction:
    used = sum(p.rect.area() * p.item.dz for pallet in pallets for layer in pallet for p in layer.placements)
    available = len(pallets) * budget.deck_l * budget.deck_w * budget.usable_h
    if available == 0:
        return Fraction(0)
    return Fraction(used, available)


def _score(pallets: list[list[LayerPlan]], budget: Budget) -> tuple[int, int, Fraction]:
    return (len(pallets), _mixed_layer_count(pallets), -_volume_used_frac(pallets, budget))


def _run_plan_job(
    name: str,
    skus: Sequence[SkuLayer],
    qty: Sequence[int],
    budget: Budget,
    top_only: Sequence[bool],
) -> list[list[LayerPlan]] | None:
    """R21 perf: one `PLAN_ORDER` plan, run exactly as `run_portfolio`'s
    serial loop used to inline it -- a top-level, picklable function so
    `run_portfolio` can hand it to `executor.map` (a bound method or a
    closure can't be pickled for a `ProcessPoolExecutor`). Pure: no I/O,
    no globals beyond `PLAN_ORDER`'s own parsing, same as `separate_plan`
    and `mixed_plan` themselves.

    R25 (task S7): `stack_plan` lives in its own module (`stack.py`) and
    is imported here, lazily (function-scope, not at module top) --
    `stack.py` itself imports several of this module's helpers
    (`assign_first_fit`, `_effective_full_count`, ...), so a top-level
    import here would be circular. The deferred import is free of cost
    beyond the first call (Python caches the loaded module) and never
    runs at all for a request whose `PLAN_ORDER` entries are all
    `separate`/`mixed/...`.
    """
    if name == "separate":
        return separate_plan(skus, qty, budget, top_only=top_only)
    if name.startswith("stack/"):
        from palletopt_solver.mixed.stack import stack_plan

        _, placer = name.split("/")
        return stack_plan(skus, qty, budget, placer=placer, top_only=top_only)
    _, placer, tol_str = name.split("/")
    tol_ppm = round(float(tol_str) * 1_000_000)
    return mixed_plan(skus, qty, budget, placer=placer, tol_ppm=tol_ppm, top_only=top_only)


def run_portfolio(
    skus: Sequence[SkuLayer],
    qty: Sequence[int],
    budget: Budget,
    *,
    top_only: Sequence[bool],
    executor: Executor | None = None,
) -> tuple[str, list[list[LayerPlan]], list[dict]]:
    """§5.1 step 5 / C2: run every plan in `PLAN_ORDER`, abandoning any
    that would exceed `MAX_PALLETS`; pick fewest pallets, then fewest
    mixed layers, then highest `volume_used_frac`, then plan order
    (first strict improvement wins, so an exact tie keeps the earlier
    plan).

    R21 perf (parallel portfolio): the plans are independent pure
    functions of (skus, qty, budget, top_only), so when executor is
    given, every plan runs as a job on it. R28 step 4: the (potentially
    long) stack/... jobs are submitted first -- ahead of the shorter
    separate/mixed/... jobs that would otherwise queue ahead of them in
    PLAN_ORDER's own order -- so the pool starts them immediately
    instead of after 4-5 shorter jobs already queued; results are
    looked back up by name afterwards and restored to plan_names' own
    order before the scoring loop below, which is therefore bit-for-bit
    the same serial logic regardless of submission order. executor=None
    (the default) runs the identical _run_plan_job calls inline, one at
    a time, in plan_names' order -- the original serial path,
    unchanged.

    R28 step 3 (criterion-8 perf, task S7-F1): the two stack/... plans
    only run when _remainder_pool_size (pure, deterministic) is at most
    STACK_MAX_REMAINDER_CASES -- above that they are left out of
    plan_names below entirely, so they never appear in plans_tried
    either (no wire-format change; spec Sec 5.1 documents the gate
    sentence). This is the other half of bounding a stack plan's total
    work alongside stack.py's own STACK_MAX_HEIGHTS and cheap-skip
    prefilters -- the gate caps how many remainder cases a stack plan
    is ever asked to drain, not just the per-call cost of draining
    them.
    """
    if _remainder_pool_size(skus, qty, budget) <= STACK_MAX_REMAINDER_CASES:
        plan_names = PLAN_ORDER
    else:
        plan_names = tuple(name for name in PLAN_ORDER if not name.startswith("stack/"))

    if executor is None:
        results = [_run_plan_job(name, skus, qty, budget, top_only) for name in plan_names]
    else:
        stack_names = tuple(name for name in plan_names if name.startswith("stack/"))
        other_names = tuple(name for name in plan_names if not name.startswith("stack/"))
        submission_order = stack_names + other_names
        submitted = list(
            executor.map(
                _run_plan_job,
                submission_order,
                repeat(skus),
                repeat(qty),
                repeat(budget),
                repeat(top_only),
            )
        )
        results_by_name = dict(zip(submission_order, submitted, strict=True))
        results = [results_by_name[name] for name in plan_names]

    plans_tried: list[dict] = []
    best_name: str | None = None
    best_pallets: list[list[LayerPlan]] | None = None
    best_score: tuple[int, int, Fraction] | None = None

    for name, pallets in zip(plan_names, results, strict=True):
        plans_tried.append(
            {"plan": name, "pallets": None if pallets is None else len(pallets), "abandoned": pallets is None}
        )

        if pallets is not None:
            score = _score(pallets, budget)
            if best_score is None or score < best_score:
                best_name, best_pallets, best_score = name, pallets, score

    if best_pallets is None or best_name is None:
        # R16: a typed, documented exception (not a bare RuntimeError) so
        # the API layer (and S5's build.py, which lets this propagate) can
        # map it to a 422 at ["body", "skus"] without guessing at intent.
        raise MixedLimitError(all_plans_abandoned_message())

    return best_name, best_pallets, plans_tried
