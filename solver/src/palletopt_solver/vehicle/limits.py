"""Request-size limits and the door-orientation/footprint helpers for
vehicle-load v1 (spec §6.4-6.5; task T1). `door_orientations` is a small
pure helper reused by `load_vehicle` (task T2, `vehicle/load.py`): it only
needs the vehicle's door width and a load's footprint sides, so it is
computable before any solving, both here (for the §6.5 footprint cap) and
in the floor-packing checks.
"""

from typing import TYPE_CHECKING

from palletopt_solver.units import q

if TYPE_CHECKING:
    from palletopt_solver.vehicle.models import UnitLoad, Vehicle

# §6.5 constants: `loads` <= 200 and distinct floor footprints per request <= 50,
# both checked before any solving.
MAX_LOADS = 200
MAX_FOOTPRINTS = 50


def passes_height(load: "UnitLoad", vehicle: "Vehicle") -> bool:
    """True when `load` passes both of spec §6.4 step 1's height checks:
    not TOO_TALL (`height <= vehicle.inside_mm.height`) and not
    DOOR_TOO_LOW (`height <= vehicle.door_mm.height`). Shared by
    `distinct_footprints` (controller ruling R6) and `load_vehicle`'s
    per-load height gate (`vehicle/load.py`) so "which loads need a
    floor solve" has exactly one definition, reused rather than
    duplicated, for both the §6.5 cap and `meta.distinct_footprints`.
    """
    height_um = q(load.height_mm)
    return height_um <= q(vehicle.inside_mm.height) and height_um <= q(vehicle.door_mm.height)


def door_orientations(load: "UnitLoad", vehicle: "Vehicle", allow_rotation: bool) -> tuple[str, ...]:
    """Subset of `("length_across", "width_across")` the load can enter
    the door in (spec §6.4 step 2): "length across" (the footprint length
    runs across the vehicle width) is allowed iff `length <= door.width`;
    "width across" iff `width <= door.width`. `allow_rotation = False`
    keeps only "width across" (the pallet's length runs along the
    vehicle, spec's words). An empty result means `DOOR_TOO_NARROW`:
    neither side passes the door in any orientation.
    """
    orientations: list[str] = []
    if load.length_mm <= vehicle.door_mm.width:
        orientations.append("length_across")
    if load.width_mm <= vehicle.door_mm.width:
        orientations.append("width_across")
    if not allow_rotation:
        orientations = [o for o in orientations if o == "width_across"]
    return tuple(orientations)


def _orientation_label(orientations: tuple[str, ...]) -> str | None:
    """Maps a door-orientation set to the §6.2 footprint-key/`orientations`
    label, or `None` when the set is empty (no floor solve is ever run for
    such a load: it fails `DOOR_TOO_NARROW` before reaching the floor)."""
    if len(orientations) == 2:
        return "both"
    if len(orientations) == 1:
        return orientations[0]
    return None


def footprint_key(load: "UnitLoad", vehicle: "Vehicle", gap_mm: float, allow_rotation: bool) -> str | None:
    """The §6.2 footprint key `"<length_um>x<width_um>|g<gap_um>|<both|length_across|width_across>"`,
    or `None` when the load can't enter the door in any orientation (so it
    never needs a floor solve and doesn't consume a footprint slot)."""
    label = _orientation_label(door_orientations(load, vehicle, allow_rotation))
    if label is None:
        return None
    length_um = q(load.length_mm)
    width_um = q(load.width_mm)
    gap_um = q(gap_mm)
    return f"{length_um}x{width_um}|g{gap_um}|{label}"


def distinct_footprints(inputs) -> int:
    """Count of distinct §6.2 footprint keys among `inputs.loads` that
    actually need a floor solve (spec §6.5's cap; controller ruling R6):
    loads failing either height check (TOO_TALL, DOOR_TOO_LOW) or the
    door-width check are excluded, since none of those ever reach a
    floor solve. Computed in the `VehicleLoadInputs` validator and reused
    verbatim by `load_vehicle` for `meta.distinct_footprints` (one
    definition, not two) -- height and door filtering only need
    `vehicle` and each load's dims, so this is cheap, closed-form, and
    runs before any solving.
    """
    keys = {
        footprint_key(load, inputs.vehicle, inputs.gap_mm, inputs.allow_rotation)
        for load in inputs.loads
        if passes_height(load, inputs.vehicle)
    }
    keys.discard(None)
    return len(keys)
