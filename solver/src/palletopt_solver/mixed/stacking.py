"""Stacking rules for the mixed-pallet solver (task S3): flush support
(C3), overlap-proportional crush (C4), the combined per-layer admission
check `can_add`, and layer density (C5). Spec: C3, C4, C5, §5.3.

All geometry is integer micrometres, all weights integer milligrams
(slice 1's quantization, already applied by the time `LayerPlan`s reach
this module); no floats anywhere in the load-bearing math.
"""

from collections.abc import Sequence
from fractions import Fraction

from palletopt_solver.mixed.geom import Budget, LayerPlan, Placed


def support_ok(lower: LayerPlan, upper: LayerPlan, min_support_ppm: int) -> bool:
    """§5.3 / C3: every placement of `upper` must have at least
    `min_support_ppm` parts-per-million of its footprint over the flush
    (top-of-layer) cases of `lower`. Exact integer comparison:
    `Σ overlap × 1_000_000 ≥ min_support_ppm × area`.
    """
    flush_below = lower.flush()
    for placed in upper.placements:
        area = placed.rect.area()
        total_overlap = sum(placed.rect.overlap(f.rect) for f in flush_below)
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
        flush_indices = [idx for idx, p in enumerate(lower.placements) if p.item.dz == lower.height]
        lower_loads = loads[i - 1]

        for upper_idx, placed in enumerate(upper.placements):
            total = placed.item.weight + upper_loads[upper_idx]
            if total == 0:
                continue
            overlaps = [(idx, placed.rect.overlap(lower.placements[idx].rect)) for idx in flush_indices]
            overlaps = [(idx, o) for idx, o in overlaps if o > 0]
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
                best_idx = _largest_overlap_idx(overlaps, lower.placements)
                lower_loads[best_idx] += remainder

    return loads


def density(layer: LayerPlan) -> Fraction:
    """§5.3 / C5: layer weight ÷ Σ footprint area of its cases, as an
    exact `Fraction` (never a float — density comparisons drive layer
    ordering and must be exact)."""
    return Fraction(layer.weight(), layer.footprint_area())


def can_add(pallet: Sequence[LayerPlan], layer: LayerPlan, budget: Budget) -> bool:
    """Combined admission check for adding `layer` on top of `pallet`
    (bottom-to-top so far): cumulative height within `usable_h`, total
    weight within `payload`, support against the current top (the deck
    supports layer 0 fully), crush within every placed case's SKU limit
    on the would-be stack, and refusal once the pallet's top is a
    top-only layer (closed pallet)."""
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

    stack = [*pallet, layer]
    stack_loads = crush_loads(stack)
    for stack_layer, layer_loads in zip(stack, stack_loads, strict=True):
        for placed, load in zip(stack_layer.placements, layer_loads, strict=True):
            limit = budget.crush_limit[placed.item.sku_index]
            if limit is not None and load > limit:
                return False

    return True
