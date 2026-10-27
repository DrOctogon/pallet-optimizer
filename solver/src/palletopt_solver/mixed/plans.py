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
from dataclasses import replace
from fractions import Fraction

from palletopt_solver.mixed.geom import Budget, Item, LayerPlan, SkuLayer
from palletopt_solver.mixed.layers import full_layer, height_bands, pack_bands, partial_layer
from palletopt_solver.mixed.limits import MAX_PALLETS
from palletopt_solver.mixed.stacking import can_add, density

PLAN_ORDER = (
    "separate",
    "mixed/extreme_point/0.15",
    "mixed/max_rects/0.15",
    "mixed/extreme_point/0",
    "mixed/max_rects/0",
)

_KIND_RANK = {"full": 0, "partial": 1, "mixed": 2}


def _as_top_only(layer: LayerPlan) -> LayerPlan:
    """Relabel a layer (and every one of its items) as the top-only
    `kind` (spec §5.3/§5.4): `full_layer`/`partial_layer` don't know a
    SKU's top-only flag (see the module deviation note), so the plan
    functions apply it after the fact."""
    placements = tuple(replace(p, item=replace(p.item, top_only=True)) for p in layer.placements)
    return LayerPlan(kind="top", height=layer.height, placements=placements)


def _k_for_sku(sku: SkuLayer, budget: Budget, *, is_top_only: bool) -> int:
    """§5.4: `k = min(k_h, k_w, k_c)`, `k = 1` for top-only SKUs."""
    if is_top_only:
        return 1
    k_h = budget.usable_h // sku.dz
    k_w = budget.payload // (sku.n * sku.weight)
    crush_limit = budget.crush_limit[sku.sku_index]
    k_c = (crush_limit // sku.weight) + 1 if crush_limit is not None else k_h + k_w + 1
    return max(1, min(k_h, k_w, k_c))


def separate_plan(
    skus: Sequence[SkuLayer], qty: Sequence[int], budget: Budget, *, top_only: Sequence[bool]
) -> list[list[LayerPlan]] | None:
    """§5.4: each placeable SKU gets its own dedicated pallets, in input
    order. Identical full layers stack in columns of `k`; the remainder
    becomes one partial layer, placed on the last such pallet if
    `can_add` passes, else a new pallet. `None` if the total pallet count
    would exceed `MAX_PALLETS` (abandoned)."""
    pallets: list[list[LayerPlan]] = []
    for sku, q in zip(skus, qty, strict=True):
        is_top = top_only[sku.sku_index]
        n = sku.n
        full = q // n
        rem = q % n
        k = _k_for_sku(sku, budget, is_top_only=is_top)

        whole_pallets, leftover_full = divmod(full, k)
        for _ in range(whole_pallets):
            layer = full_layer(sku, budget.deck_l, budget.deck_w)
            if is_top:
                layer = _as_top_only(layer)
            pallets.append([layer for _ in range(k)])

        last: list[LayerPlan] = []
        for _ in range(leftover_full):
            layer = full_layer(sku, budget.deck_l, budget.deck_w)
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
    """§5.1 step 4: full layers as slabs; remainders pooled, split into
    normal and top-only streams, each height-banded and packed; every
    layer then ordered and first-fit assigned (§5.3)."""
    all_layers: list[LayerPlan] = []
    normal_items: list[Item] = []
    top_items: list[Item] = []

    for sku, q in zip(skus, qty, strict=True):
        is_top = top_only[sku.sku_index]
        n = sku.n
        full = q // n
        rem = q % n

        for _ in range(full):
            layer = full_layer(sku, budget.deck_l, budget.deck_w)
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
    `MAX_PALLETS` (abandoned)."""
    normal = sorted((layer for layer in layers if layer.kind != "top"), key=_layer_sort_key)
    topped = sorted((layer for layer in layers if layer.kind == "top"), key=_layer_sort_key)

    pallets: list[list[LayerPlan]] = []

    def _place(layer: LayerPlan) -> bool:
        for pallet in pallets:
            if can_add(pallet, layer, budget):
                pallet.append(layer)
                return True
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


def run_portfolio(
    skus: Sequence[SkuLayer], qty: Sequence[int], budget: Budget, *, top_only: Sequence[bool]
) -> tuple[str, list[list[LayerPlan]], list[dict]]:
    """§5.1 step 5 / C2: run every plan in `PLAN_ORDER`, abandoning any
    that would exceed `MAX_PALLETS`; pick fewest pallets, then fewest
    mixed layers, then highest `volume_used_frac`, then plan order
    (first strict improvement wins, so an exact tie keeps the earlier
    plan)."""
    plans_tried: list[dict] = []
    best_name: str | None = None
    best_pallets: list[list[LayerPlan]] | None = None
    best_score: tuple[int, int, Fraction] | None = None

    for name in PLAN_ORDER:
        if name == "separate":
            pallets = separate_plan(skus, qty, budget, top_only=top_only)
        else:
            _, placer, tol_str = name.split("/")
            tol_ppm = round(float(tol_str) * 1_000_000)
            pallets = mixed_plan(skus, qty, budget, placer=placer, tol_ppm=tol_ppm, top_only=top_only)

        plans_tried.append(
            {"plan": name, "pallets": None if pallets is None else len(pallets), "abandoned": pallets is None}
        )

        if pallets is not None:
            score = _score(pallets, budget)
            if best_score is None or score < best_score:
                best_name, best_pallets, best_score = name, pallets, score

    if best_pallets is None or best_name is None:
        raise RuntimeError("every candidate plan was abandoned (exceeded MAX_PALLETS)")

    return best_name, best_pallets, plans_tried
