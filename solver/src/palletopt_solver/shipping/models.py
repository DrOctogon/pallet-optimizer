"""Wire models for `POST /api/shipping/estimate` (spec §2.5).

Frozen, `extra="forbid"`, mirroring every other solver wire module.
Float outputs are rounded at construction by the estimate code:
`actual_lb`/`weight_lb` to 3 dp, `cube_ft3`/`density_lb_ft3` to 4 dp,
`linear_ft` to 1 dp (half-up). `nmfc_class` is a string so "92.5" never
becomes a float.
"""

from typing import Literal

import pydantic_core
from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_PACKAGES = 200
MAX_HANDLING_UNITS = 60
MAX_HU_COUNT = 2000  # the Phase 4 MAX_PALLETS


class _Wire(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Carrier = Literal["fedex", "ups", "usps"]
TrucksBasis = Literal["exact", "approximate", "rough"]


class PackageIn(_Wire):
    ref: str = Field(min_length=1, max_length=120)
    length_mm: float = Field(ge=1, le=20000)
    width_mm: float = Field(ge=1, le=20000)
    height_mm: float = Field(ge=1, le=20000)
    weight_kg: float = Field(gt=0, le=50000)


class HandlingUnitIn(_Wire):
    """One pallet as tendered: dims include the deck and any overhang;
    weight includes the pallet (spec §2.3)."""

    ref: str = Field(min_length=1, max_length=120)
    length_mm: float = Field(ge=1, le=20000)
    width_mm: float = Field(ge=1, le=20000)
    height_mm: float = Field(ge=1, le=20000)
    weight_kg: float = Field(gt=0, le=50000)
    count: int = Field(ge=1, le=MAX_HU_COUNT)
    stackable: bool = False


class EstimateRequest(_Wire):
    schema_version: Literal[1]
    packages: list[PackageIn] = Field(default_factory=list, max_length=MAX_PACKAGES)
    handling_units: list[HandlingUnitIn] = Field(default_factory=list, max_length=MAX_HANDLING_UNITS)

    @model_validator(mode="after")
    def _not_both_empty(self) -> "EstimateRequest":
        if not self.packages and not self.handling_units:
            raise pydantic_core.ValidationError.from_exception_data(
                "EstimateRequest",
                [
                    {
                        "type": "value_error",
                        "loc": ("packages",),
                        "input": [],
                        "ctx": {"error": ValueError("give at least one package or handling unit")},
                    }
                ],
            )
        return self


class Flag(_Wire):
    # e.g. "AH", "Large", "Over max", "USPS nonstd", "USPS oversize", "USPS over max", "usps_dim_capped"
    code: str
    sub: str | None = None  # e.g. "length_22_30", "length_over_30", "volume_over_2ft3"
    text: str  # the rule in words, with its source


class CarrierParcelEstimate(_Wire):
    dims_in: tuple[int, int, int]  # longest first, rounded up
    cube_in3: int
    actual_lb: float
    actual_lb_up: int
    dim_lb: int | None  # None when DIM doesn't apply (USPS <= 1 ft3)
    billable_lb: int
    flags: list[Flag]
    notes: list[str]


class ByCarrier(_Wire):
    fedex: CarrierParcelEstimate
    ups: CarrierParcelEstimate
    usps: CarrierParcelEstimate


class PackageEstimate(_Wire):
    ref: str
    by_carrier: ByCarrier


class HandlingUnitEstimate(_Wire):
    ref: str
    count: int
    dims_in: tuple[int, int, int]  # as given (length, width, height), each rounded up; NOT sorted
    cube_ft3: float
    weight_lb: float
    density_lb_ft3: float
    nmfc_class: str


class ShipmentEstimate(_Wire):
    pallets: int
    weight_lb: float
    linear_ft: float
    volume_ltl_advisory: bool
    trucks_53ft: int
    trucks_basis: TrucksBasis
    ftl_suggested: bool


class EstimateResult(_Wire):
    schema_version: Literal[1]
    rules_effective_from: str  # ISO date
    packages: list[PackageEstimate]
    handling_units: list[HandlingUnitEstimate]
    shipment: ShipmentEstimate | None
