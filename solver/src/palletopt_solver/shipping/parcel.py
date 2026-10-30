"""Per-package parcel estimate: DIM weight, billable weight, surcharge flags.

Spec §2.2. Every threshold is read from the `RuleSet` the caller passes in;
the only numeric literal in this module is the 3-dp rounding of
`actual_lb` (spec §2.2/§2.5), which is a display-precision choice, not a
carrier rule.

R10 (S-C1): `actual_lb_up` and every weight-threshold comparison use the
EXACT pound value (`lb(pkg.weight_kg)`), never the 3-dp display value --
rounding first and then ceiling/comparing can under-quote by a whole
pound right at a boundary (e.g. exact 1299.00027 lb rounds to 1299.000 at
3 dp, which would ceil to 1299 instead of the correct 1300). Only the
*displayed* `actual_lb` field is rounded, and only for display.
"""

import math
from decimal import ROUND_HALF_UP, Decimal

from palletopt_solver.shipping.models import (
    ByCarrier,
    CarrierParcelEstimate,
    Flag,
    PackageEstimate,
    PackageIn,
)
from palletopt_solver.shipping.rules import FedExRules, RuleSet, UpsRules, UspsRules
from palletopt_solver.shipping.units import lb, lb_up, length_plus_girth, sorted_dims_in

_UPS_DIM_NOTE = "UPS DIM assumes daily/account rates (\u00f7139)"


def _round_half_up(value: float, ndigits: int) -> float:
    """`value` rounded half-up to `ndigits` decimal places (R11 / M-M1):
    Decimal, not `round()`, which uses banker's rounding and would round
    an exact `x.x5` tie to even instead of always up.
    """
    quant = Decimal(1).scaleb(-ndigits)
    return float(Decimal(repr(value)).quantize(quant, rounding=ROUND_HALF_UP))


def _dim_lb(cube_in3: int, divisor: int) -> int:
    """Ceiling-divide cube by the carrier's DIM divisor."""
    return math.ceil(cube_in3 / divisor)


def _fedex_estimate(
    dims_in: tuple[int, int, int],
    cube_in3: int,
    actual_lb_exact: float,
    actual_lb_display: float,
    actual_lb_up_val: int,
    lg: int,
    r: FedExRules,
) -> CarrierParcelEstimate:
    longest, second, _third = dims_in
    dim_lb = _dim_lb(cube_in3, r.dim_divisor)
    billable = max(actual_lb_up_val, dim_lb)
    flags: list[Flag] = []
    if (
        longest > r.ah_longest_in
        or second > r.ah_second_in
        or actual_lb_exact > r.ah_weight_lb
        or lg > r.ah_length_girth_in
    ):
        flags.append(
            Flag(
                code="AH",
                text=(
                    f"FedEx additional handling: longest side > {r.ah_longest_in} in, second-longest "
                    f"side > {r.ah_second_in} in, actual weight > {r.ah_weight_lb} lb, or length+girth "
                    f"> {r.ah_length_girth_in} in."
                ),
            )
        )
    over_max_fedex = (
        actual_lb_exact > r.over_max_weight_lb
        or longest > r.over_max_length_in
        or lg > r.over_max_length_girth_in
    )
    if over_max_fedex:
        flags.append(
            Flag(
                code="Over max",
                text=(
                    f"Exceeds FedEx Ground limits: weight > {r.over_max_weight_lb} lb, longest side > "
                    f"{r.over_max_length_in} in, or length+girth > {r.over_max_length_girth_in} in."
                ),
            )
        )
    return CarrierParcelEstimate(
        dims_in=dims_in,
        cube_in3=cube_in3,
        actual_lb=actual_lb_display,
        actual_lb_up=actual_lb_up_val,
        dim_lb=dim_lb,
        billable_lb=billable,
        flags=flags,
        notes=[],
    )


def _ups_estimate(
    dims_in: tuple[int, int, int],
    cube_in3: int,
    actual_lb_exact: float,
    actual_lb_display: float,
    actual_lb_up_val: int,
    lg: int,
    r: UpsRules,
) -> CarrierParcelEstimate:
    longest, second, _third = dims_in
    dim_lb = _dim_lb(cube_in3, r.dim_divisor)
    billable = max(actual_lb_up_val, dim_lb)
    flags: list[Flag] = []
    large = (
        lg > r.large_length_girth_in
        or longest > r.large_length_in
        or cube_in3 > r.large_cube_in3
        or actual_lb_exact > r.large_weight_lb
    )
    ah = (
        longest > r.ah_longest_in
        or second > r.ah_second_in
        or actual_lb_exact > r.ah_weight_lb
        or cube_in3 > r.ah_cube_in3
    )
    if large:
        billable = max(billable, r.large_min_billable_lb)
        flags.append(
            Flag(
                code="Large",
                text=(
                    f"UPS Large package: length+girth > {r.large_length_girth_in} in, longest side > "
                    f"{r.large_length_in} in, cube > {r.large_cube_in3} in\u00b3, or actual weight > "
                    f"{r.large_weight_lb} lb. Suppresses UPS AH; billable weight is at least "
                    f"{r.large_min_billable_lb} lb."
                ),
            )
        )
    elif ah:
        # UPS rule: Large suppresses AH, so AH only applies when Large does not.
        flags.append(
            Flag(
                code="AH",
                text=(
                    f"UPS additional handling: longest side > {r.ah_longest_in} in, second-longest side "
                    f"> {r.ah_second_in} in, actual weight > {r.ah_weight_lb} lb, or cube > "
                    f"{r.ah_cube_in3} in\u00b3."
                ),
            )
        )
    over_max_ups = (
        actual_lb_exact > r.over_max_weight_lb
        or longest > r.over_max_length_in
        or lg > r.over_max_length_girth_in
    )
    if over_max_ups:
        flags.append(
            Flag(
                code="Over max",
                text=(
                    f"Exceeds UPS daily-rate limits: weight > {r.over_max_weight_lb} lb, longest side > "
                    f"{r.over_max_length_in} in, or length+girth > {r.over_max_length_girth_in} in."
                ),
            )
        )
    return CarrierParcelEstimate(
        dims_in=dims_in,
        cube_in3=cube_in3,
        actual_lb=actual_lb_display,
        actual_lb_up=actual_lb_up_val,
        dim_lb=dim_lb,
        billable_lb=billable,
        flags=flags,
        notes=[_UPS_DIM_NOTE],
    )


def _usps_estimate(
    dims_in: tuple[int, int, int],
    cube_in3: int,
    actual_lb_exact: float,
    actual_lb_display: float,
    actual_lb_up_val: int,
    lg: int,
    r: UspsRules,
) -> CarrierParcelEstimate:
    longest = dims_in[0]
    flags: list[Flag] = []
    dim_lb: int | None
    if cube_in3 > r.dim_threshold_in3:
        dim_lb = _dim_lb(cube_in3, r.dim_divisor)
        billable = max(actual_lb_up_val, min(dim_lb, r.dim_cap_lb))
        if dim_lb > r.dim_cap_lb:
            flags.append(
                Flag(
                    code="usps_dim_capped",
                    text=f"USPS DIM weight above {r.dim_cap_lb} lb is billed at {r.dim_cap_lb} lb.",
                )
            )
    else:
        dim_lb = None
        billable = actual_lb_up_val
    if actual_lb_exact > r.max_weight_lb or lg > r.max_length_girth_in:
        flags.append(
            Flag(
                code="USPS over max",
                text=(
                    f"Exceeds USPS limits: actual weight > {r.max_weight_lb} lb, or length+girth > "
                    f"{r.max_length_girth_in} in."
                ),
            )
        )
    if r.oversize_above_in < lg <= r.max_length_girth_in:
        flags.append(
            Flag(
                code="USPS oversize",
                text=(
                    f"USPS oversize: length+girth is between {r.oversize_above_in} in (exclusive) and "
                    f"{r.max_length_girth_in} in (inclusive)."
                ),
            )
        )
    if r.nonstd_length_above_in < longest <= r.nonstd_length_upper_in:
        flags.append(
            Flag(
                code="USPS nonstd",
                sub="length_22_30",
                text=(
                    f"USPS nonstandard length: longest side is between {r.nonstd_length_above_in} in "
                    f"(exclusive) and {r.nonstd_length_upper_in} in (inclusive)."
                ),
            )
        )
    if longest > r.nonstd_length_upper_in:
        flags.append(
            Flag(
                code="USPS nonstd",
                sub="length_over_30",
                text=f"USPS nonstandard length: longest side > {r.nonstd_length_upper_in} in.",
            )
        )
    if cube_in3 > r.nonstd_volume_in3:
        flags.append(
            Flag(
                code="USPS nonstd",
                sub="volume_over_2ft3",
                text=f"USPS nonstandard volume: cube > {r.nonstd_volume_in3} in\u00b3.",
            )
        )
    return CarrierParcelEstimate(
        dims_in=dims_in,
        cube_in3=cube_in3,
        actual_lb=actual_lb_display,
        actual_lb_up=actual_lb_up_val,
        dim_lb=dim_lb,
        billable_lb=billable,
        flags=flags,
        notes=[],
    )


def parcel_estimate(pkg: PackageIn, rules: RuleSet) -> PackageEstimate:
    """The per-carrier parcel estimate for one package (spec §2.2)."""
    dims_in = sorted_dims_in(pkg.length_mm, pkg.width_mm, pkg.height_mm)
    cube_in3 = dims_in[0] * dims_in[1] * dims_in[2]
    # R10: ceil the EXACT pound value, never the rounded display value.
    actual_lb_exact = lb(pkg.weight_kg)
    actual_lb_up_val = lb_up(actual_lb_exact)
    actual_lb_display = _round_half_up(actual_lb_exact, 3)
    lg = length_plus_girth(dims_in)

    fedex = _fedex_estimate(
        dims_in, cube_in3, actual_lb_exact, actual_lb_display, actual_lb_up_val, lg, rules.fedex
    )
    ups = _ups_estimate(
        dims_in, cube_in3, actual_lb_exact, actual_lb_display, actual_lb_up_val, lg, rules.ups
    )
    usps = _usps_estimate(
        dims_in, cube_in3, actual_lb_exact, actual_lb_display, actual_lb_up_val, lg, rules.usps
    )

    return PackageEstimate(ref=pkg.ref, by_carrier=ByCarrier(fedex=fedex, ups=ups, usps=usps))
