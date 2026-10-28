"""Pydantic wire-format models for mixed-pallet v4 (spec §4.1, §4.2, §4.4,
C9). Own `_Wire` base (separate model tree from slice 1's, C9), though it
reuses slice 1's `Pallet` and `Upright` where the shape is identical.

Field names match the design spec's domain model exactly.
"""

from typing import Literal

import pydantic_core
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from palletopt_solver.mixed.limits import MAX_PALLETS, MAX_SKUS, MAX_TOTAL_CASES, raw_lower_bound
from palletopt_solver.models import Pallet, Upright

LayerKind = Literal["full", "partial", "mixed", "top"]
UnplaceableReason = Literal["TOO_TALL", "TOO_HEAVY", "FOOTPRINT_TOO_LARGE", "FOOTPRINT_TOO_FINE"]
Strategy = Literal["separate", "mixed"]

_SKU_ID_PATTERN = r"^[A-Za-z0-9 ._/-]{1,40}$"


class _Wire(BaseModel):
    """Base for every mixed-pallet v4 wire model: no unknown fields, immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class MixedSku(_Wire):
    sku_id: str = Field(pattern=_SKU_ID_PATTERN)
    name: str | None = Field(default=None, max_length=80)
    length_mm: float = Field(ge=1, le=20000)
    width_mm: float = Field(ge=1, le=20000)
    height_mm: float = Field(ge=1, le=20000)
    weight_kg: float = Field(gt=0, le=10000)
    qty: int = Field(ge=1, le=20000)
    allowed_upright: list[Upright] = Field(default_factory=lambda: ["H"], min_length=1)
    max_load_on_top_kg: float | None = Field(default=None, ge=0)
    top_only: bool = False

    @field_validator("allowed_upright")
    @classmethod
    def _no_duplicate_uprights(cls, value: list[Upright]) -> list[Upright]:
        if len(set(value)) != len(value):
            raise ValueError("allowed_upright must not contain duplicates")
        return value


class MixedConstraints(_Wire):
    max_load_height_mm: float = Field(gt=0, le=20000)
    max_gross_weight_kg: float = Field(gt=0)
    min_support_frac: float = Field(default=0.75, ge=0.5, le=1.0)
    # Phase 4.1 (task S9, spec B2): the optional load-balance limit. `None`
    # (default) means no limit, in which case every solver choice stays
    # byte-identical to Phase 4 (criterion 1).
    max_cog_offset_mm: float | None = Field(default=None, ge=0, le=5000)


class MixedPalletInputs(_Wire):
    schema_version: Literal[4]
    mode: Literal["mixed_pallet"]
    skus: list[MixedSku] = Field(min_length=1, max_length=MAX_SKUS)
    pallet: Pallet
    constraints: MixedConstraints

    @model_validator(mode="after")
    def _cross_field_rules(self) -> "MixedPalletInputs":
        # Order matches spec §4.1: duplicate sku_id, total qty cap, raw
        # bound cap, load height vs pallet height, max gross vs pallet
        # weight. Each raises on the first violation found, as a
        # pydantic_core.ValidationError with an explicit loc (same
        # pattern as slice 1 `models.Inputs`), so the field path survives
        # through FastAPI's 422 detail.
        seen: set[str] = set()
        for i, sku in enumerate(self.skus):
            if sku.sku_id in seen:
                raise pydantic_core.ValidationError.from_exception_data(
                    "MixedPalletInputs",
                    [
                        {
                            "type": "value_error",
                            "loc": ("skus", i, "sku_id"),
                            "input": sku.sku_id,
                            "ctx": {"error": ValueError(f"duplicate sku_id {sku.sku_id!r}")},
                        }
                    ],
                )
            seen.add(sku.sku_id)

        total_qty = sum(sku.qty for sku in self.skus)
        if total_qty > MAX_TOTAL_CASES:
            raise pydantic_core.ValidationError.from_exception_data(
                "MixedPalletInputs",
                [
                    {
                        "type": "value_error",
                        "loc": ("skus",),
                        "input": total_qty,
                        "ctx": {
                            "error": ValueError(
                                f"total qty {total_qty} exceeds the limit of {MAX_TOTAL_CASES} cases"
                            )
                        },
                    }
                ],
            )

        raw = raw_lower_bound(self)
        if raw > MAX_PALLETS:
            raise pydantic_core.ValidationError.from_exception_data(
                "MixedPalletInputs",
                [
                    {
                        "type": "value_error",
                        "loc": ("skus",),
                        "input": raw,
                        "ctx": {
                            "error": ValueError(
                                f"this order needs at least {raw} pallets, over the limit of {MAX_PALLETS}"
                            )
                        },
                    }
                ],
            )

        if self.constraints.max_load_height_mm <= self.pallet.height_mm:
            raise pydantic_core.ValidationError.from_exception_data(
                "MixedPalletInputs",
                [
                    {
                        "type": "value_error",
                        "loc": ("constraints", "max_load_height_mm"),
                        "input": self.constraints.max_load_height_mm,
                        "ctx": {
                            "error": ValueError("constraints.max_load_height_mm must exceed pallet.height_mm")
                        },
                    }
                ],
            )

        if self.constraints.max_gross_weight_kg <= self.pallet.weight_kg:
            raise pydantic_core.ValidationError.from_exception_data(
                "MixedPalletInputs",
                [
                    {
                        "type": "value_error",
                        "loc": ("constraints", "max_gross_weight_kg"),
                        "input": self.constraints.max_gross_weight_kg,
                        "ctx": {
                            "error": ValueError(
                                "constraints.max_gross_weight_kg must exceed pallet.weight_kg"
                            )
                        },
                    }
                ],
            )
        return self


class LowerBound(_Wire):
    volume: int
    weight: int
    value: int


class MixedSummary(_Wire):
    pallets: int
    builds: int
    cases: int
    lower_bound: LowerBound
    volume_used_frac: float
    full_layers: int
    mixed_layers: int
    strategy: Strategy
    plan: str
    top_only_pallets: int
    # Phase 4.1 (task S9, spec B6): the maximum `PalletBuild.cog_offset_mm`
    # over every build; 0 for a result with no builds.
    max_cog_offset_mm: float


class SkuCount(_Wire):
    sku_id: str
    cases: int


class MixedPlacement(_Wire):
    sku_id: str
    x_mm: float
    y_mm: float
    z_mm: float
    dx_mm: float
    dy_mm: float
    dz_mm: float
    upright: Upright
    build_order: int


class MixedLayer(_Wire):
    index: int
    kind: LayerKind
    z_mm: float
    height_mm: float
    weight_kg: float
    placements: list[MixedPlacement]


class PalletBuild(_Wire):
    build_id: str
    copies: int
    load_height_mm: float
    gross_weight_kg: float
    sku_counts: list[SkuCount]
    layers: list[MixedLayer]
    # Phase 4.1 (task S9, spec B1/B5/B6): the load's centre-of-gravity
    # horizontal offset from the deck centre, always computed (0 for a
    # build with no placements). `cog_within_limit` is `None` when no
    # limit is set (`constraints.max_cog_offset_mm is None`), else `True`/
    # `False` against that limit -- `False` is possible even for a
    # single-layer build (spec B5: "Single layer — can't be rebalanced by
    # stacking"), since `can_add` never checks balance on an empty pallet.
    cog_offset_mm: float
    cog_within_limit: bool | None


class SkuTotal(_Wire):
    sku_id: str
    requested: int
    placed: int
    unplaceable: int


class UnplaceableSku(_Wire):
    sku_id: str
    qty: int
    reason: UnplaceableReason
    detail: str


class PlanTried(_Wire):
    plan: str
    pallets: int | None
    abandoned: bool


class MixedMeta(_Wire):
    timings_ms: dict[str, float]
    pool_degraded: bool
    plans_tried: list[PlanTried]


class MixedPalletResult(_Wire):
    schema_version: Literal[4]
    mode: Literal["mixed_pallet"]
    summary: MixedSummary
    builds: list[PalletBuild]
    sku_totals: list[SkuTotal]
    unplaceable: list[UnplaceableSku]
    meta: MixedMeta
