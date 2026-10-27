"""Mixed-pallet v4 (Phase 4, spec 2026-10-26): per-SKU flat-layer solver
and its wire format. Depends on slice 1 only (not casedesign, innerdesign
or vehicle).
"""

from palletopt_solver.mixed import limits
from palletopt_solver.mixed.build import build_mixed_pallets
from palletopt_solver.mixed.geom import (
    Budget,
    Item,
    LayerKind,
    LayerPlan,
    Placed,
    Rect,
    SkuLayer,
    Unplaceable,
)
from palletopt_solver.mixed.models import (
    LowerBound,
    MixedConstraints,
    MixedLayer,
    MixedMeta,
    MixedPalletInputs,
    MixedPalletResult,
    MixedPlacement,
    MixedSku,
    MixedSummary,
    PalletBuild,
    PlanTried,
    SkuCount,
    SkuTotal,
    UnplaceableSku,
)

__all__ = [
    "Budget",
    "Item",
    "LayerKind",
    "LayerPlan",
    "LowerBound",
    "MixedConstraints",
    "MixedLayer",
    "MixedMeta",
    "MixedPalletInputs",
    "MixedPalletResult",
    "MixedPlacement",
    "MixedSku",
    "MixedSummary",
    "PalletBuild",
    "Placed",
    "PlanTried",
    "Rect",
    "SkuCount",
    "SkuLayer",
    "SkuTotal",
    "Unplaceable",
    "UnplaceableSku",
    "build_mixed_pallets",
    "limits",
]
