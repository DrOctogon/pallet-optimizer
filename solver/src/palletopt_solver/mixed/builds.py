"""Grouping pallets into builds (C8), build_order, and wire-result
assembly for the mixed-pallet solver (task S5). Spec: §4.2 (all), §5.1
step 6, §5.5, C8, C10.

Pallets produced by `plans.run_portfolio` are a `list[list[LayerPlan]]`
(bottom-up, internal integer µm/mg). This module turns that into the wire
`MixedPalletResult`: group physically identical pallets into `PalletBuild`s
with a copy count (C8), assign each placement's 1-based `build_order`
(layer index, then the placer's never-re-sorted emission order within the
layer), compute every summary metric, and list `sku_totals` /
`unplaceable` in input order.
"""

from collections import defaultdict
from collections.abc import Sequence
from fractions import Fraction

from palletopt_solver.mixed.geom import Budget, LayerPlan, SkuLayer, Unplaceable
from palletopt_solver.mixed.models import (
    LowerBound,
    MixedLayer,
    MixedMeta,
    MixedPalletInputs,
    MixedPalletResult,
    MixedPlacement,
    MixedSummary,
    PalletBuild,
    PlanTried,
    SkuCount,
    SkuTotal,
    UnplaceableSku,
)
from palletopt_solver.mixed.stacking import cog_offset_mm as _cog_offset_mm
from palletopt_solver.mixed.stacking import cog_within_limit as _cog_within_limit
from palletopt_solver.units import kg, mm, q, qw


def _ceil_div(numerator: int, denominator: int) -> int:
    """Exact integer ceiling division (numerator >= 0, denominator > 0)."""
    return -(-numerator // denominator)


def _pallet_key(pallet: Sequence[LayerPlan]) -> tuple:
    """Spec §4.2: two pallets are the same build iff their placements are
    equal placement-for-placement (sku, rect, upright, in canonical order
    z, y, x, sku), on the internal integer µm/mg values. `z` here is the
    cumulative height of the layers below (strictly increasing layer to
    layer, since every non-empty layer has `height > 0`), so sorting the
    whole pallet's flattened cases by `(z, y, x, sku_index)` reproduces the
    bottom-up layer order with each layer's own placements canonically
    ordered -- robust even if two equal-content layers were ever emitted in
    a different internal order (rects never overlap, so `(y, x)` alone
    already disambiguates every case within one layer). `upright` is
    omitted from the key: within one `build_mixed_pallets` call a SKU
    keeps exactly one upright throughout (§4.3), so it is already implied
    by `sku_index` and adds no discriminating information.
    """
    rows: list[tuple[int, int, int, int, int, int, int]] = []
    z = 0
    for layer in pallet:
        for placed in layer.placements:
            rows.append(
                (
                    z,
                    placed.rect.y,
                    placed.rect.x,
                    placed.item.sku_index,
                    placed.rect.dx,
                    placed.rect.dy,
                    placed.item.dz,
                )
            )
        z += layer.height
    rows.sort()
    return tuple(rows)


def group_pallets(
    pallets: Sequence[Sequence[LayerPlan]],
) -> list[tuple[Sequence[LayerPlan], int, int]]:
    """C8: group physically identical pallets. Returns one entry per
    distinct build -- `(representative_pallet, copies, first_pallet_index)`
    -- sorted copies descending, then `first_pallet_index` ascending (the
    §4.2 build order; `build_id`s are assigned in this order)."""
    first_pallet: dict[tuple, Sequence[LayerPlan]] = {}
    copies: dict[tuple, int] = defaultdict(int)
    first_index: dict[tuple, int] = {}
    order: list[tuple] = []

    for idx, pallet in enumerate(pallets):
        key = _pallet_key(pallet)
        if key not in first_pallet:
            first_pallet[key] = pallet
            first_index[key] = idx
            order.append(key)
        copies[key] += 1

    groups = [(first_pallet[key], copies[key], first_index[key]) for key in order]
    groups.sort(key=lambda g: (-g[1], g[2]))
    return groups


def _sku_case_counts(pallet: Sequence[LayerPlan]) -> dict[int, int]:
    counts: dict[int, int] = defaultdict(int)
    for layer in pallet:
        for placed in layer.placements:
            counts[placed.item.sku_index] += 1
    return dict(counts)


def _pallet_layers_wire(
    pallet: Sequence[LayerPlan], sku_ids: Sequence[str], uprights: dict[int, str]
) -> tuple[list[MixedLayer], int, int]:
    """One build's layers to wire shape (§4.2 `Layer`/`MixedPlacement`),
    plus the load height and gross weight added *on top of the pallet
    itself* (integer µm/mg; the caller adds the pallet's own height and
    weight). `build_order` is 1-based, bottom-up: layer index then the
    layer's own (never re-sorted) placement emission order."""
    layers_wire: list[MixedLayer] = []
    z = 0
    order = 1
    for index, layer in enumerate(pallet):
        placements_wire: list[MixedPlacement] = []
        for placed in layer.placements:
            sku_index = placed.item.sku_index
            placements_wire.append(
                MixedPlacement(
                    sku_id=sku_ids[sku_index],
                    x_mm=mm(placed.rect.x),
                    y_mm=mm(placed.rect.y),
                    z_mm=mm(z),
                    dx_mm=mm(placed.rect.dx),
                    dy_mm=mm(placed.rect.dy),
                    dz_mm=mm(placed.item.dz),
                    upright=uprights[sku_index],
                    build_order=order,
                )
            )
            order += 1
        layers_wire.append(
            MixedLayer(
                index=index,
                kind=layer.kind,
                z_mm=mm(z),
                height_mm=mm(layer.height),
                weight_kg=kg(layer.weight()),
                placements=placements_wire,
            )
        )
        z += layer.height
    gross_weight_mg = sum(layer.weight() for layer in pallet)
    return layers_wire, z, gross_weight_mg


def _build_to_wire(
    pallet: Sequence[LayerPlan],
    copies: int,
    build_id: str,
    sku_ids: Sequence[str],
    uprights: dict[int, str],
    pallet_h_um: int,
    pallet_weight_mg: int,
    budget: Budget,
) -> PalletBuild:
    layers_wire, load_height_um, gross_weight_mg = _pallet_layers_wire(pallet, sku_ids, uprights)
    sku_counts = [
        SkuCount(sku_id=sku_ids[sku_index], cases=cases)
        for sku_index, cases in sorted(_sku_case_counts(pallet).items())
    ]
    # Phase 4.1 (task S9, spec B1/B5/B6): the offset is always computed
    # (0 for a build with no placements); `cog_within_limit` is `None`
    # when no limit is set, else the same exact-integer B4 test applied
    # to this build's own finished stack (so a single-layer build that
    # `can_add` never balance-checked while building -- spec B3 -- can
    # still correctly report `False` here, spec B5).
    offset_mm = _cog_offset_mm(pallet, budget)
    within_limit = (
        _cog_within_limit(pallet, budget.max_cog_um, budget) if budget.max_cog_um is not None else None
    )
    return PalletBuild(
        build_id=build_id,
        copies=copies,
        load_height_mm=mm(pallet_h_um + load_height_um),
        gross_weight_kg=kg(pallet_weight_mg + gross_weight_mg),
        sku_counts=sku_counts,
        layers=layers_wire,
        cog_offset_mm=offset_mm,
        cog_within_limit=within_limit,
    )


def _lower_bound(
    outcomes: Sequence[SkuLayer | Unplaceable], qty_by_index: Sequence[int], budget: Budget
) -> LowerBound:
    """§5.5: computed over placeable cases only (post-classification) --
    distinct from the §4.4 pre-search `raw_lower_bound`, which is
    deliberately pessimistic and counts every SKU, placeable or not."""
    total_volume = 0
    total_weight = 0
    for outcome in outcomes:
        if isinstance(outcome, SkuLayer):
            qty = qty_by_index[outcome.sku_index]
            total_volume += qty * outcome.rects[0].area() * outcome.dz
            total_weight += qty * outcome.weight

    capacity_volume = budget.deck_l * budget.deck_w * budget.usable_h
    capacity_weight = budget.payload
    volume_bound = _ceil_div(total_volume, capacity_volume) if capacity_volume > 0 else 0
    weight_bound = _ceil_div(total_weight, capacity_weight) if capacity_weight > 0 else 0
    return LowerBound(volume=volume_bound, weight=weight_bound, value=max(volume_bound, weight_bound))


def _volume_used_frac(pallets: Sequence[Sequence[LayerPlan]], budget: Budget) -> float:
    """§4.2: Σ case volume ÷ (pallets × deck area × usable height), as an
    exact `Fraction` then rounded to 6 dp (global constraints: ratios are
    rounded to 6 dp)."""
    used = sum(
        placed.rect.area() * placed.item.dz
        for pallet in pallets
        for layer in pallet
        for placed in layer.placements
    )
    available = len(pallets) * budget.deck_l * budget.deck_w * budget.usable_h
    if available == 0:
        return 0.0
    return round(float(Fraction(used, available)), 6)


def assemble_result(
    inputs: MixedPalletInputs,
    outcomes: Sequence[SkuLayer | Unplaceable],
    plan_name: str,
    pallets: Sequence[Sequence[LayerPlan]],
    plans_tried: Sequence[dict],
    budget: Budget,
    pool_degraded: bool,
) -> MixedPalletResult:
    """§5.1 step 6: assemble the wire `MixedPalletResult` from the chosen
    portfolio plan's pallets, grouped into builds (C8), plus `sku_totals`
    and `unplaceable` (both in input order, C10) and `summary`.

    `meta.timings_ms` is left empty here: `build.py` fills it in after
    timing this very call (an "assemble" stage duration can't be known
    from inside the function being timed).
    """
    sku_ids = [sku.sku_id for sku in inputs.skus]
    uprights = {o.sku_index: o.upright for o in outcomes if isinstance(o, SkuLayer)}
    qty_by_index = [sku.qty for sku in inputs.skus]
    pallet_h_um = q(inputs.pallet.height_mm)
    pallet_weight_mg = qw(inputs.pallet.weight_kg)

    groups = group_pallets(pallets)
    builds_wire: list[PalletBuild] = []
    full_layers = mixed_layers = top_only_pallets = 0
    cases_total = 0
    for i, (pallet, copies, _first_index) in enumerate(groups, start=1):
        builds_wire.append(
            _build_to_wire(pallet, copies, f"B{i}", sku_ids, uprights, pallet_h_um, pallet_weight_mg, budget)
        )
        full_layers += copies * sum(1 for layer in pallet if layer.kind == "full")
        mixed_layers += copies * sum(1 for layer in pallet if layer.kind == "mixed")
        if len(pallet) == 1 and pallet[0].kind == "top":
            top_only_pallets += copies
        cases_total += copies * sum(len(layer.placements) for layer in pallet)

    sku_totals: list[SkuTotal] = []
    unplaceable_wire: list[UnplaceableSku] = []
    outcome_by_index = {o.sku_index: o for o in outcomes}
    for i, sku in enumerate(inputs.skus):
        outcome = outcome_by_index[i]
        if isinstance(outcome, Unplaceable):
            unplaceable_wire.append(
                UnplaceableSku(
                    sku_id=sku.sku_id, qty=outcome.qty, reason=outcome.reason, detail=outcome.detail
                )
            )
            placed, unplaceable_qty = sku.qty - outcome.qty, outcome.qty
        else:
            placed, unplaceable_qty = sku.qty, 0
        sku_totals.append(
            SkuTotal(sku_id=sku.sku_id, requested=sku.qty, placed=placed, unplaceable=unplaceable_qty)
        )

    strategy = "separate" if plan_name == "separate" else "mixed"
    max_cog_offset_mm = max((b.cog_offset_mm for b in builds_wire), default=0.0)
    summary = MixedSummary(
        pallets=len(pallets),
        builds=len(builds_wire),
        cases=cases_total,
        lower_bound=_lower_bound(outcomes, qty_by_index, budget),
        volume_used_frac=_volume_used_frac(pallets, budget),
        full_layers=full_layers,
        mixed_layers=mixed_layers,
        strategy=strategy,
        plan=plan_name,
        top_only_pallets=top_only_pallets,
        max_cog_offset_mm=max_cog_offset_mm,
    )
    meta = MixedMeta(
        timings_ms={},
        pool_degraded=pool_degraded,
        plans_tried=[PlanTried(**entry) for entry in plans_tried],
    )
    return MixedPalletResult(
        schema_version=4,
        mode="mixed_pallet",
        summary=summary,
        builds=builds_wire,
        sku_totals=sku_totals,
        unplaceable=unplaceable_wire,
        meta=meta,
    )
