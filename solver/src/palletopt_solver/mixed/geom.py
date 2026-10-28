"""Internal geometry and layer-plan dataclasses for the mixed-pallet
solver (interfaces fixed up front, task C1).

Frozen, slotted dataclasses only (no pydantic): these live on the hot
path (placers, stacking, plan search) where pydantic's validation
overhead would be paid on every layer and placement. Wire conversion
happens once, at the edges (`models.py` in, `builds.py` out).

All lengths are integer micrometres, all weights integer milligrams,
matching slice 1's `units.py` quantization.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class Rect:
    """An axis-aligned footprint rectangle; deck coordinates, origin at a
    deck corner."""

    x: int
    y: int
    dx: int
    dy: int

    def area(self) -> int:
        return self.dx * self.dy

    def overlap(self, other: "Rect") -> int:
        """Intersection area with `other`; 0 when disjoint or only
        edge-touching (a zero-width or zero-height intersection)."""
        ix = max(0, min(self.x + self.dx, other.x + other.dx) - max(self.x, other.x))
        iy = max(0, min(self.y + self.dy, other.y + other.dy) - max(self.y, other.y))
        return ix * iy


@dataclass(frozen=True, slots=True)
class Item:
    """One case to place."""

    key: int  # unique within one build_mixed_pallets call: SKU input order, then case order
    sku_index: int  # index into inputs.skus
    dx: int  # footprint in the SKU's harvested orientation
    dy: int
    dz: int  # height in the SKU's chosen upright
    weight: int  # mg
    top_only: bool


@dataclass(frozen=True, slots=True)
class Placed:
    item: Item
    rect: Rect  # rect.dx/dy equal (item.dx, item.dy) or swapped (90 degree in-plane turn)


LayerKind = Literal["full", "partial", "mixed", "top"]


@dataclass(frozen=True, slots=True)
class LayerPlan:
    kind: LayerKind
    height: int  # max placed dz (C3)
    placements: tuple[Placed, ...]  # emission order (becomes build_order); never re-sorted geometrically

    def weight(self) -> int:
        return sum(p.item.weight for p in self.placements)

    def footprint_area(self) -> int:
        return sum(p.rect.area() for p in self.placements)

    def flush(self) -> tuple[Placed, ...]:
        """Placements whose case top is at the layer's top (C3): exact
        integer equality, no epsilon. A shorter case in a height-banded
        layer leaves an air gap and supports nothing."""
        return tuple(p for p in self.placements if p.item.dz == self.height)


@dataclass(frozen=True, slots=True)
class SkuLayer:
    """`skulayer.py`'s output for a placeable SKU: its best full layer."""

    sku_index: int
    upright: str  # "H" | "W" | "L"
    n: int  # cases per full layer
    rects: tuple[Rect, ...]  # slice 1 layer_a in micrometres, in solve()'s order
    dz: int  # per case
    weight: int  # per case, mg
    family: str
    proven_optimal: bool


@dataclass(frozen=True, slots=True)
class Unplaceable:
    sku_index: int
    reason: Literal["TOO_TALL", "TOO_HEAVY", "FOOTPRINT_TOO_LARGE", "FOOTPRINT_TOO_FINE"]
    qty: int
    detail: str  # metric sentence, spec §8.1


@dataclass(frozen=True, slots=True)
class Budget:
    """Per-request pallet limits, integers."""

    deck_l: int
    deck_w: int
    usable_h: int  # max_load_height - pallet height
    payload: int  # max gross - pallet weight (mg)
    min_support_ppm: int  # round(min_support_frac * 1e6)
    crush_limit: tuple[int | None, ...]  # mg per sku_index; None = no limit
    # Phase 4.1 (task S9, spec B2/B7): the optional load-balance limit,
    # floored to integer µm (`q_floor`, upper-limit convention, matching
    # `usable_h`/`payload`); `None` means no limit, in which case every
    # solver choice stays byte-identical to Phase 4 (spec B2). Added last,
    # with a default, so every existing positional/keyword `Budget(...)`
    # call site (tests included) keeps working unchanged.
    max_cog_um: int | None = None
