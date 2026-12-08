"""Freight estimate: NMFC density class, linear feet, trucks needed, FTL
suggestion (spec §2.3), and the top-level `estimate` (spec §2.5).

Pure functions only; every threshold comes from the `RuleSet` passed in
(no numeric thresholds inline here, matching `units.py`/`rules.py`'s own
rule). `trucks_53ft` calls the real vehicle solver (`load_vehicle`) when
the shipment is small and regular enough, and falls back to a closed-form
floor-and-payload bound otherwise (spec §2.5, M-C2).
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from math import ceil, floor

from palletopt_solver.shipping.models import (
    EstimateRequest,
    EstimateResult,
    HandlingUnitEstimate,
    HandlingUnitIn,
    PackageEstimate,
    ShipmentEstimate,
    TrucksBasis,
)
from palletopt_solver.shipping.rules import RuleSet, current_rules
from palletopt_solver.shipping.units import IN3_PER_FT3, KG_PER_LB, inch_up
from palletopt_solver.vehicle.limits import MAX_FOOTPRINTS
from palletopt_solver.vehicle.load import load_vehicle
from palletopt_solver.vehicle.models import UnitLoad, Vehicle, VehicleLoadInputs
from palletopt_solver.vehicle.presets import VEHICLE_PRESETS

# UnitLoad's own allowed ranges (vehicle/models.py): footprint sides
# 300..5,000 mm, height 1..4,500 mm. A handling unit outside this range
# can never be built into a `UnitLoad`, so `trucks_53ft` must fall back
# to the closed-form bound for it rather than let `load_vehicle` raise.
_UNIT_LOAD_SIDE_MIN_MM = 300.0
_UNIT_LOAD_SIDE_MAX_MM = 5000.0
_UNIT_LOAD_HEIGHT_MIN_MM = 1.0
_UNIT_LOAD_HEIGHT_MAX_MM = 4500.0


def _van_preset() -> Vehicle:
    """The `key == "us-53-van"` entry of `VEHICLE_PRESETS` (a tuple)."""
    return next(v for v in VEHICLE_PRESETS if v.key == "us-53-van")


def _exact_lb(weight_kg: float) -> float:
    """The exact (unrounded) pound value of a kilogram weight."""
    return weight_kg / KG_PER_LB


def _half_up(value: Decimal, exp: str) -> float:
    """`value` rounded half-up to the decimal places in `exp` (e.g.
    `"0.1"`), as a float. Decimal, not `round()` (M-M1): `round()` uses
    banker's rounding, which would turn an exact `x.x5` into `x.x` on
    ties half the time instead of always rounding up.
    """
    return float(value.quantize(Decimal(exp), rounding=ROUND_HALF_UP))


def _round_half_up(value: float, ndigits: int) -> float:
    """`value` (a float) rounded half-up to `ndigits` decimal places
    (R11 / M-M1), for the display fields `cube_ft3`, `weight_lb` and
    `density_lb_ft3` -- same Decimal half-up rule as `_half_up`, just
    taking a float input instead of a pre-built Decimal.
    """
    quant = Decimal(1).scaleb(-ndigits)
    return float(Decimal(repr(value)).quantize(quant, rounding=ROUND_HALF_UP))


def nmfc_class(density_lb_ft3: float, rules: RuleSet) -> str:
    """The NMFC density class (spec §2.3): each band in
    `rules.freight.nmfc_bands` is `(upper_exclusive, class)` in ascending
    density order, so the first band whose upper bound the density is
    strictly below is the answer; a density at or above the last band's
    upper bound (currently 50) is `rules.freight.nmfc_top_class`.
    """
    for upper, cls in rules.freight.nmfc_bands:
        if density_lb_ft3 < upper:
            return cls
    return rules.freight.nmfc_top_class


def handling_unit_estimate(hu: HandlingUnitIn, rules: RuleSet) -> HandlingUnitEstimate:
    """One handling unit's cube, weight, density and NMFC class (spec
    §2.3). Density is computed from the *exact* (unrounded) weight and
    cube -- using the already-rounded display fields instead would drift
    the density's 4th decimal place off the spec's worked example (F1:
    8.9287, not 8.9288).
    """
    dims_in = (inch_up(hu.length_mm), inch_up(hu.width_mm), inch_up(hu.height_mm))
    cube_ft3_exact = (dims_in[0] * dims_in[1] * dims_in[2]) / IN3_PER_FT3
    weight_lb_exact = _exact_lb(hu.weight_kg)
    density_exact = weight_lb_exact / cube_ft3_exact
    return HandlingUnitEstimate(
        ref=hu.ref,
        count=hu.count,
        dims_in=dims_in,
        cube_ft3=_round_half_up(cube_ft3_exact, 4),
        weight_lb=_round_half_up(weight_lb_exact, 3),
        density_lb_ft3=_round_half_up(density_exact, 4),
        nmfc_class=nmfc_class(density_exact, rules),
    )


def _row_rule(length_in: int, width_in: int, van_width_in: int) -> tuple[int, int]:
    """The §2.3 per-row rule: pallets across a van of inside width
    `van_width_in` = `max(floor(van_width_in / W), floor(van_width_in /
    L))`, using whichever orientation fits more across; the row depth is
    the *other* side. On a tie, the orientation with the shorter row
    depth wins (the GMA 48x40 "turned" loading). Returns `(per_row,
    row_depth_in)`.
    """
    across_w = van_width_in // width_in  # W across, L is the row depth
    across_l = van_width_in // length_in  # L across, W is the row depth
    if across_w > across_l:
        return across_w, length_in
    if across_l > across_w:
        return across_l, width_in
    return across_w, min(length_in, width_in)


def _linear_ft_line(count: int, per_row: int, row_depth_in: int) -> Decimal:
    rows = ceil(count / per_row)
    return Decimal(rows) * Decimal(row_depth_in) / Decimal(12)


def _within_unit_load_range(hu: HandlingUnitIn) -> bool:
    sides_ok = all(
        _UNIT_LOAD_SIDE_MIN_MM <= side <= _UNIT_LOAD_SIDE_MAX_MM for side in (hu.length_mm, hu.width_mm)
    )
    height_ok = _UNIT_LOAD_HEIGHT_MIN_MM <= hu.height_mm <= _UNIT_LOAD_HEIGHT_MAX_MM
    return sides_ok and height_ok


def _closed_form_units_per_vehicle(hu: HandlingUnitIn, van: Vehicle, van_len_in: int) -> int:
    """§2.5's closed-form floor-and-payload bound for one line: floor cap
    = `floor(van_len / row_depth) * per_row` (the §2.3 row rule), payload
    cap = `floor(payload_kg / weight_kg)`, and `units_per_vehicle` = the
    smaller of the two. May be 0 (a unit heavier than the van's payload,
    or longer than the van, can't fit even one -- see R12 in
    `_trucks_closed_form`, which handles that case explicitly rather than
    silently clamping it to 1).
    """
    length_in = inch_up(hu.length_mm)
    width_in = inch_up(hu.width_mm)
    van_width_in = inch_up(van.inside_mm.width)
    per_row, row_depth_in = _row_rule(length_in, width_in, van_width_in)
    floor_cap = floor(van_len_in / row_depth_in) * per_row
    payload_cap = floor(van.max_payload_kg / hu.weight_kg)
    return min(floor_cap, payload_cap)


def _trucks_via_load_vehicle(
    hus: list[HandlingUnitIn], van: Vehicle, rules: RuleSet
) -> tuple[int, TrucksBasis] | None:
    """Tries the `load_vehicle` path (spec §2.5): returns `(trucks,
    basis)` with `basis` "exact" (single line) or "approximate" (several
    lines), or `None` when the gate fails (too many distinct footprints,
    or any footprint outside `UnitLoad`'s range) and the caller should
    fall back to the closed-form bound. The footprint cap is the smaller
    of the RuleSet's own gate and the vehicle solver's hard `MAX_FOOTPRINTS`
    (so a future RuleSet change above the solver's own cap can't crash
    `load_vehicle`'s own request validator instead of falling back here).
    """
    max_footprints = min(rules.freight.trucks_load_vehicle_max_footprints, MAX_FOOTPRINTS)
    distinct_footprints = {(hu.length_mm, hu.width_mm) for hu in hus}
    if len(distinct_footprints) > max_footprints or any(not _within_unit_load_range(hu) for hu in hus):
        return None

    loads = [
        UnitLoad(
            key=f"hu-{i}",
            length_mm=hu.length_mm,
            width_mm=hu.width_mm,
            height_mm=hu.height_mm,
            gross_weight_kg=hu.weight_kg,
            units=1,
        )
        for i, hu in enumerate(hus)
    ]
    inputs = VehicleLoadInputs(schema_version=1, mode="vehicle_load", vehicle=van, loads=loads)
    result = load_vehicle(inputs)

    total_trucks = Decimal(0)
    for hu, lr in zip(hus, result.loads, strict=True):
        if lr.units_per_vehicle <= 0:
            return None  # degenerate (e.g. too tall/heavy for even one): fall back to closed-form
        total_trucks += Decimal(hu.count) / Decimal(lr.units_per_vehicle)

    trucks = ceil(total_trucks)
    basis: TrucksBasis = "exact" if len(hus) == 1 else "approximate"
    return trucks, basis


def _trucks_closed_form(hus: list[HandlingUnitIn], van: Vehicle) -> int:
    van_len_in = inch_up(van.inside_mm.length)
    total_trucks = Decimal(0)
    for hu in hus:
        units_per_vehicle = _closed_form_units_per_vehicle(hu, van, van_len_in)
        if units_per_vehicle <= 0:
            # R12 / S-I2: a handling unit heavier than the van's max
            # payload (or longer than the van) can't ship single-high
            # even alone -- count it as 1 truck per unit rather than
            # silently clamping to "1 fits per van" (which would
            # under-count trucks for an infeasible load).
            total_trucks += Decimal(hu.count)
        else:
            total_trucks += Decimal(hu.count) / Decimal(units_per_vehicle)
    return ceil(total_trucks)


def shipment_estimate(hus: list[HandlingUnitIn], rules: RuleSet) -> ShipmentEstimate:
    """The whole shipment's pallets, weight, linear feet, trucks and FTL
    suggestion (spec §2.3). Called only when `hus` is non-empty;
    `estimate()` returns `shipment=None` otherwise.
    """
    van = _van_preset()
    van_width_in = inch_up(van.inside_mm.width)

    pallets = sum(hu.count for hu in hus)
    weight_lb_exact = sum(_exact_lb(hu.weight_kg) * hu.count for hu in hus)

    linear_ft_total = Decimal(0)
    for hu in hus:
        length_in = inch_up(hu.length_mm)
        width_in = inch_up(hu.width_mm)
        per_row, row_depth_in = _row_rule(length_in, width_in, van_width_in)
        linear_ft_total += _linear_ft_line(hu.count, per_row, row_depth_in)
    linear_ft = _half_up(linear_ft_total, "0.1")

    volume_ltl_advisory = Decimal(str(linear_ft)) > Decimal(str(rules.freight.volume_ltl_linear_ft))

    via_load_vehicle = _trucks_via_load_vehicle(hus, van, rules)
    trucks_basis: TrucksBasis
    if via_load_vehicle is not None:
        trucks_53ft, trucks_basis = via_load_vehicle
    else:
        trucks_53ft = _trucks_closed_form(hus, van)
        trucks_basis = "rough"

    ftl_suggested = (
        pallets >= rules.freight.ftl_suggest_pallets or weight_lb_exact >= rules.freight.ftl_suggest_lb
    )

    return ShipmentEstimate(
        pallets=pallets,
        weight_lb=_round_half_up(weight_lb_exact, 3),
        linear_ft=linear_ft,
        volume_ltl_advisory=volume_ltl_advisory,
        trucks_53ft=trucks_53ft,
        trucks_basis=trucks_basis,
        ftl_suggested=ftl_suggested,
    )


def estimate(req: EstimateRequest, today: date) -> EstimateResult:
    """The `POST /api/shipping/estimate` result (spec §2.5): one
    `PackageEstimate` per parcel package, one `HandlingUnitEstimate` per
    pallet line, and a shipment summary (`None` when there are no
    handling units).
    """
    rules = current_rules(today)

    packages: list[PackageEstimate] = []
    if req.packages:
        from palletopt_solver.shipping.parcel import parcel_estimate

        packages = [parcel_estimate(pkg, rules) for pkg in req.packages]

    handling_units = [handling_unit_estimate(hu, rules) for hu in req.handling_units]
    shipment = shipment_estimate(req.handling_units, rules) if req.handling_units else None

    return EstimateResult(
        schema_version=1,
        rules_effective_from=rules.effective_from.isoformat(),
        packages=packages,
        handling_units=handling_units,
        shipment=shipment,
    )
