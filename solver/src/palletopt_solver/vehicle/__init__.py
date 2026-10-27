"""Vehicle-load v1 (spec §6): wire types, presets and request limits.
Depends only on slice 1's `solve()`/`limits` (via `models.Family` and
`units.q`), never on `casedesign` or `innerdesign`.
"""

from palletopt_solver.vehicle.limits import (
    MAX_FOOTPRINTS,
    MAX_LOADS,
    distinct_footprints,
    door_orientations,
    footprint_key,
)
from palletopt_solver.vehicle.load import floor_job, load_vehicle
from palletopt_solver.vehicle.models import (
    Dims3,
    DoorDims,
    Layout,
    Limiting,
    LoadResult,
    Orientations,
    Placement,
    Reason,
    UnitLoad,
    Vehicle,
    VehicleLoadInputs,
    VehicleLoadMeta,
    VehicleLoadResult,
)
from palletopt_solver.vehicle.presets import VEHICLE_PRESETS

__all__ = [
    "MAX_FOOTPRINTS",
    "MAX_LOADS",
    "VEHICLE_PRESETS",
    "Dims3",
    "DoorDims",
    "Layout",
    "Limiting",
    "LoadResult",
    "Orientations",
    "Placement",
    "Reason",
    "UnitLoad",
    "Vehicle",
    "VehicleLoadInputs",
    "VehicleLoadMeta",
    "VehicleLoadResult",
    "distinct_footprints",
    "door_orientations",
    "footprint_key",
    "floor_job",
    "load_vehicle",
]
