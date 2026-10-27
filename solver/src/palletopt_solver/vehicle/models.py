"""Wire Format vehicle-load v1 pydantic models (spec §6.1-6.2; task T1).
Mirrors slice 1's and Case Designer's `models.py` conventions exactly:
every model is frozen and forbids unknown fields (`_Wire`), and
cross-field errors are raised as `pydantic_core.ValidationError.from_exception_data`
with an explicit `loc` so FastAPI's 422 shows a field path.

This package depends only on slice 1 (`palletopt_solver.models.Family`,
`palletopt_solver.units.q`) and its own `limits` module; never on
`casedesign` or `innerdesign` (spec §6, package docstring).
"""

from typing import Literal

import pydantic_core
from pydantic import BaseModel, ConfigDict, Field, model_validator

from palletopt_solver.models import Family
from palletopt_solver.vehicle import limits as vlimits

Limiting = Literal["floor", "payload", "door", "height"] | None
Reason = Literal["DOOR_TOO_NARROW", "DOOR_TOO_LOW", "TOO_TALL", "FOOTPRINT_TOO_FINE"] | None
Orientations = Literal["both", "length_across", "width_across"] | None


class _Wire(BaseModel):
    """Base for every vehicle-load v1 wire-format model: no unknown
    fields, immutable."""

    model_config = ConfigDict(extra="forbid", frozen=True)


# --- §6.1 entities -------------------------------------------------------


class Dims3(_Wire):
    """A vehicle's inside dims (spec §6.1): `length` 1,000..20,000 mm,
    `width` 1,000..3,500 mm, `height` 1,000..4,500 mm."""

    length: float = Field(ge=1000, le=20000)
    width: float = Field(ge=1000, le=3500)
    height: float = Field(ge=1000, le=4500)


class DoorDims(_Wire):
    """A vehicle's door opening (spec §6.1): each side 500..5,000 mm.
    Checked against `Vehicle.inside_mm` by `Vehicle`'s cross-field rule,
    not here (a bare `DoorDims` has no inside dims to compare against)."""

    width: float = Field(ge=500, le=5000)
    height: float = Field(ge=500, le=5000)


class Vehicle(_Wire):
    key: str
    name: str
    kind: Literal["container", "trailer", "custom"]
    inside_mm: Dims3
    door_mm: DoorDims
    max_payload_kg: float = Field(gt=0, le=60000)
    source: str = ""  # "" for custom vehicles (global-constraints.md Wire Formats)

    @model_validator(mode="after")
    def _door_within_inside(self) -> "Vehicle":
        if self.door_mm.width > self.inside_mm.width:
            raise pydantic_core.ValidationError.from_exception_data(
                "Vehicle",
                [
                    {
                        "type": "value_error",
                        "loc": ("door_mm", "width"),
                        "input": self.door_mm.width,
                        "ctx": {"error": ValueError("door_mm.width must not exceed inside_mm.width")},
                    }
                ],
            )
        if self.door_mm.height > self.inside_mm.height:
            raise pydantic_core.ValidationError.from_exception_data(
                "Vehicle",
                [
                    {
                        "type": "value_error",
                        "loc": ("door_mm", "height"),
                        "input": self.door_mm.height,
                        "ctx": {"error": ValueError("door_mm.height must not exceed inside_mm.height")},
                    }
                ],
            )
        return self


class UnitLoad(_Wire):
    """A single-high pallet/case load placed on the vehicle floor (spec
    §6.1). Footprint sides 300..5,000 mm; height 1..4,500 mm."""

    key: str = Field(max_length=120)
    length_mm: float = Field(ge=300, le=5000)
    width_mm: float = Field(ge=300, le=5000)
    height_mm: float = Field(ge=1, le=4500)
    gross_weight_kg: float = Field(gt=0)
    units: int = Field(ge=1)


class VehicleLoadInputs(_Wire):
    schema_version: Literal[1]
    mode: Literal["vehicle_load"]
    vehicle: Vehicle
    loads: list[UnitLoad] = Field(min_length=1, max_length=vlimits.MAX_LOADS)
    gap_mm: float = Field(default=0.0, ge=0, le=200)
    allow_rotation: bool = True

    @model_validator(mode="after")
    def _footprint_cap(self) -> "VehicleLoadInputs":
        # §6.5: distinct floor footprints per request <= MAX_FOOTPRINTS,
        # checked before any solving (per-load size failures are a
        # per-load reason, not a 422 -- that's `load_vehicle`'s job, T2).
        count = vlimits.distinct_footprints(self)
        if count > vlimits.MAX_FOOTPRINTS:
            raise pydantic_core.ValidationError.from_exception_data(
                "VehicleLoadInputs",
                [
                    {
                        "type": "value_error",
                        "loc": ("loads",),
                        "input": count,
                        "ctx": {
                            "error": ValueError(
                                f"this request has {count} distinct pallet footprints, over the "
                                f"limit of {vlimits.MAX_FOOTPRINTS}; reduce the number of "
                                "different pallet shapes"
                            )
                        },
                    }
                ],
            )
        return self


# --- §6.2 result -----------------------------------------------------------


class LoadResult(_Wire):
    key: str
    count: int = Field(ge=0)
    floor_count: int = Field(ge=0)
    payload_count: int = Field(ge=0)
    units_per_vehicle: int = Field(ge=0)
    limiting: Limiting = None
    reason: Reason = None
    turned_count: int = Field(ge=0)
    orientations: Orientations = None
    payload_used_kg: float = Field(ge=0)
    payload_used_frac: float = Field(ge=0)
    floor_used_frac: float = Field(ge=0)
    cube_used_frac: float = Field(ge=0)
    layout_key: str | None = None  # null when count 0


class Placement(_Wire):
    x_mm: float
    y_mm: float
    dx_mm: float
    dy_mm: float


class Layout(_Wire):
    family: Family
    proven_optimal: bool
    placements: list[Placement]


class VehicleLoadMeta(_Wire):
    distinct_footprints: int = Field(ge=0)
    pool_degraded: bool = False
    timings_ms: dict[str, float] = Field(default_factory=dict)


class VehicleLoadResult(_Wire):
    schema_version: Literal[1]
    solver_version: str
    loads: list[LoadResult]
    layouts: dict[str, Layout]
    meta: VehicleLoadMeta
