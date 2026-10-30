"""Independent oracle for the shipping estimates (spec §2), written from
the design spec's text ONLY (`docs/superpowers/specs/2026-10-29-shipping-
quotes-design.md` §2), for `solver/tests/shipping/test_estimate_properties
.py`.

Per the phase-6 independence rule (`.superpowers/sdd/2026-10-29-shipping-
quotes/global-constraints.md`), this module was written WITHOUT opening
`solver/src/palletopt_solver/shipping/{parcel,freight}.py`. All numeric
thresholds below are copied by hand from spec §2.2/§2.3/§2.4 as literals,
not imported from `rules.py` -- an oracle that read its thresholds from
the same `RuleSet` the real code reads would no longer be independent of
a mistake in that `RuleSet`. The one exception, explicitly allowed by the
task brief, is `palletopt_solver.shipping.units` (`inch_up`, `lb`,
`length_plus_girth`, `sorted_dims_in`): those are mechanical unit
conversions, not shipping rules, and re-deriving them would just be
re-typing the same two-line formulas from spec §2.1.

Two independence self-checks worth knowing about (see
`test_oracle_constants_match_ruleset` in the test file): the thresholds
below are cross-checked once against `RULES_2026` so a transcription slip
on either side is caught, without the day-to-day flag/billable logic
depending on that cross-check.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

from palletopt_solver.shipping import units

_EPS = 1e-9


def _ceil_eps(x: float) -> int:
    """`ceil(x - 1e-9)` (spec §2.1's epsilon), used for every US-side
    "round up" in the spec: `actual_lb_up` and both DIM-weight ceilings."""
    return math.ceil(x - _EPS)


def round_half_up(value: float, ndigits: int) -> float:
    quant = Decimal(1).scaleb(-ndigits)
    return float(Decimal(repr(value)).quantize(quant, rounding=ROUND_HALF_UP))


# ---------------------------------------------------------------------------
# Spec §2.2 thresholds, copied by hand from the design doc's prose and the
# RULES_2026 table it describes. NOT imported from rules.py (see module
# docstring).
# ---------------------------------------------------------------------------

DIM_DIVISOR = 139  # fedex, ups, usps all use 139 (spec §2.2, §2.4)
USPS_DIM_THRESHOLD_IN3 = 1728  # DIM applies only when cube > this
USPS_DIM_CAP_LB = 70  # DIM above 70 lb is billed at 70

FEDEX_AH_LONGEST_IN = 48
FEDEX_AH_SECOND_IN = 30
FEDEX_AH_WEIGHT_LB = 50
FEDEX_AH_LENGTH_GIRTH_IN = 105
FEDEX_OVER_MAX_WEIGHT_LB = 150
FEDEX_OVER_MAX_LONGEST_IN = 108
FEDEX_OVER_MAX_LENGTH_GIRTH_IN = 165

UPS_AH_LONGEST_IN = 48
UPS_AH_SECOND_IN = 30
UPS_AH_WEIGHT_LB = 50
UPS_AH_CUBE_IN3 = 10368
UPS_LARGE_LENGTH_GIRTH_IN = 130
UPS_LARGE_LONGEST_IN = 96
UPS_LARGE_CUBE_IN3 = 17280
UPS_LARGE_WEIGHT_LB = 110
UPS_LARGE_MIN_BILLABLE_LB = 90
UPS_OVER_MAX_WEIGHT_LB = 150
UPS_OVER_MAX_LONGEST_IN = 108
UPS_OVER_MAX_LENGTH_GIRTH_IN = 165

USPS_OVER_MAX_WEIGHT_LB = 70
USPS_OVER_MAX_LENGTH_GIRTH_IN = 130
USPS_OVERSIZE_ABOVE_IN = 108  # oversize: this < L+girth <= 130
USPS_NONSTD_LENGTH_ABOVE_IN = 22  # length_22_30: 22 < longest <= 30
USPS_NONSTD_LENGTH_UPPER_IN = 30  # length_over_30: longest > 30
USPS_NONSTD_VOLUME_IN3 = 3456  # volume_over_2ft3: cube > 3,456 in3 (2 ft3)

# Spec §2.3's 13-band NMFC density scale (ascending upper-exclusive bound,
# class), then the top class for density >= the last bound.
NMFC_BANDS: tuple[tuple[float, str], ...] = (
    (1.0, "400"),
    (2.0, "300"),
    (4.0, "250"),
    (6.0, "175"),
    (8.0, "125"),
    (10.0, "100"),
    (12.0, "92.5"),
    (15.0, "85"),
    (22.5, "70"),
    (30.0, "65"),
    (35.0, "60"),
    (50.0, "55"),
)
NMFC_TOP_CLASS = "50"
# Worst (lowest density) to best (highest density) class order, for the
# "class never improves as density decreases" monotonicity property.
NMFC_CLASS_RANK_ORDER: tuple[str, ...] = (
    "400",
    "300",
    "250",
    "175",
    "125",
    "100",
    "92.5",
    "85",
    "70",
    "65",
    "60",
    "55",
    NMFC_TOP_CLASS,
)

VAN_WIDTH_IN = 98  # us-53-van inside width (spec §2.3)


# ---------------------------------------------------------------------------
# Package: per-carrier billable weight + flags (spec §2.2)
# ---------------------------------------------------------------------------


def package_estimate_in(dims_in: tuple[float, float, float], weight_lb: float) -> dict:
    """Billable weight and flags per carrier, from already-converted US
    units: `dims_in` sorted longest-first (as `units.sorted_dims_in`
    produces) and the exact (unrounded) `weight_lb`.

    Returns a dict with `dims_in`, `cube_in3`, `actual_lb`, `actual_lb_up`
    and one sub-dict per carrier (`fedex`, `ups`, `usps`), each with
    `dim_lb` (`None` when DIM doesn't apply), `billable_lb`, and `flags`:
    a `set[tuple[str, str | None]]` of `(code, sub)`.
    """
    longest, second, third = dims_in
    cube_in3 = longest * second * third
    actual_lb = weight_lb
    actual_lb_up = _ceil_eps(actual_lb)
    length_girth = longest + 2 * (second + third)

    # --- FedEx -------------------------------------------------------
    fedex_dim_lb = _ceil_eps(cube_in3 / DIM_DIVISOR)
    fedex_flags: set[tuple[str, str | None]] = set()
    if (
        longest > FEDEX_AH_LONGEST_IN
        or second > FEDEX_AH_SECOND_IN
        or actual_lb > FEDEX_AH_WEIGHT_LB
        or length_girth > FEDEX_AH_LENGTH_GIRTH_IN
    ):
        fedex_flags.add(("AH", None))
    if (
        actual_lb > FEDEX_OVER_MAX_WEIGHT_LB
        or longest > FEDEX_OVER_MAX_LONGEST_IN
        or length_girth > FEDEX_OVER_MAX_LENGTH_GIRTH_IN
    ):
        fedex_flags.add(("Over max", None))
    fedex_billable_lb = max(actual_lb_up, fedex_dim_lb)

    # --- UPS -----------------------------------------------------------
    ups_dim_lb = _ceil_eps(cube_in3 / DIM_DIVISOR)
    ups_large = (
        length_girth > UPS_LARGE_LENGTH_GIRTH_IN
        or longest > UPS_LARGE_LONGEST_IN
        or cube_in3 > UPS_LARGE_CUBE_IN3
        or actual_lb > UPS_LARGE_WEIGHT_LB
    )
    ups_ah = (
        longest > UPS_AH_LONGEST_IN
        or second > UPS_AH_SECOND_IN
        or actual_lb > UPS_AH_WEIGHT_LB
        or cube_in3 > UPS_AH_CUBE_IN3
    )
    ups_flags: set[tuple[str, str | None]] = set()
    if ups_large:
        ups_flags.add(("Large", None))  # Large suppresses AH (spec §2.2)
    elif ups_ah:
        ups_flags.add(("AH", None))
    if (
        actual_lb > UPS_OVER_MAX_WEIGHT_LB
        or longest > UPS_OVER_MAX_LONGEST_IN
        or length_girth > UPS_OVER_MAX_LENGTH_GIRTH_IN
    ):
        ups_flags.add(("Over max", None))
    ups_billable_lb = max(actual_lb_up, ups_dim_lb)
    if ups_large:
        ups_billable_lb = max(ups_billable_lb, UPS_LARGE_MIN_BILLABLE_LB)

    # --- USPS ------------------------------------------------------------
    usps_dim_lb = _ceil_eps(cube_in3 / DIM_DIVISOR) if cube_in3 > USPS_DIM_THRESHOLD_IN3 else None
    usps_flags: set[tuple[str, str | None]] = set()
    if actual_lb > USPS_OVER_MAX_WEIGHT_LB or length_girth > USPS_OVER_MAX_LENGTH_GIRTH_IN:
        usps_flags.add(("USPS over max", None))
    if USPS_OVERSIZE_ABOVE_IN < length_girth <= USPS_OVER_MAX_LENGTH_GIRTH_IN:
        usps_flags.add(("USPS oversize", None))
    if USPS_NONSTD_LENGTH_ABOVE_IN < longest <= USPS_NONSTD_LENGTH_UPPER_IN:
        usps_flags.add(("USPS nonstd", "length_22_30"))
    if longest > USPS_NONSTD_LENGTH_UPPER_IN:
        usps_flags.add(("USPS nonstd", "length_over_30"))
    if cube_in3 > USPS_NONSTD_VOLUME_IN3:
        usps_flags.add(("USPS nonstd", "volume_over_2ft3"))
    usps_dim_capped = usps_dim_lb is not None and usps_dim_lb > USPS_DIM_CAP_LB
    if usps_dim_lb is None:
        usps_billable_lb = actual_lb_up
    else:
        usps_billable_lb = max(actual_lb_up, min(usps_dim_lb, USPS_DIM_CAP_LB))
    if usps_dim_capped:
        usps_flags.add(("usps_dim_capped", None))

    return {
        "dims_in": dims_in,
        "cube_in3": cube_in3,
        "actual_lb": actual_lb,
        "actual_lb_up": actual_lb_up,
        "fedex": {"dim_lb": fedex_dim_lb, "billable_lb": fedex_billable_lb, "flags": fedex_flags},
        "ups": {"dim_lb": ups_dim_lb, "billable_lb": ups_billable_lb, "flags": ups_flags},
        "usps": {"dim_lb": usps_dim_lb, "billable_lb": usps_billable_lb, "flags": usps_flags},
    }


def package_estimate_mm(length_mm: float, width_mm: float, height_mm: float, weight_kg: float) -> dict:
    """`package_estimate_in`, from the app's mm/kg wire (spec §2.1's
    `inch_up` and `lb`, via `units.py`)."""
    dims_in = units.sorted_dims_in(length_mm, width_mm, height_mm)
    weight_lb = units.lb(weight_kg)  # exact, unrounded (spec: "lb(kg)")
    return package_estimate_in(dims_in, weight_lb)


# ---------------------------------------------------------------------------
# Handling unit: density + NMFC class (spec §2.3)
# ---------------------------------------------------------------------------


def nmfc_class_for_density(density_lb_ft3: float) -> str:
    """The density-based NMFC class: "lower <= d < upper" bands (spec
    §2.3), density >= the last upper bound -> `NMFC_TOP_CLASS`."""
    for upper, cls in NMFC_BANDS:
        if density_lb_ft3 < upper:
            return cls
    return NMFC_TOP_CLASS


def nmfc_class_rank(cls: str) -> int:
    """Worst-to-best rank (0 = class 400, 12 = class 50) so "density went
    down, class must not have improved" is a simple `rank` comparison."""
    return NMFC_CLASS_RANK_ORDER.index(cls)


def handling_unit_estimate_in(dims_in: tuple[float, float, float], weight_lb: float) -> dict:
    """Density (lb/ft3) and NMFC class for one handling unit, from
    already-converted US units (dims as given -- NOT sorted, per spec
    §2.3's "the greatest dimensions including ... the pallet")."""
    length_in, width_in, height_in = dims_in
    cube_ft3 = (length_in * width_in * height_in) / units.IN3_PER_FT3
    density_lb_ft3 = weight_lb / cube_ft3
    return {
        "dims_in": dims_in,
        "cube_ft3": cube_ft3,
        "weight_lb": weight_lb,
        "density_lb_ft3": density_lb_ft3,
        "nmfc_class": nmfc_class_for_density(density_lb_ft3),
    }


def handling_unit_estimate_mm(length_mm: float, width_mm: float, height_mm: float, weight_kg: float) -> dict:
    dims_in = (units.inch_up(length_mm), units.inch_up(width_mm), units.inch_up(height_mm))
    weight_lb = units.lb(weight_kg)
    return handling_unit_estimate_in(dims_in, weight_lb)


# ---------------------------------------------------------------------------
# Linear feet for a single footprint line (spec §2.3)
# ---------------------------------------------------------------------------


def linear_ft_single_line(
    length_in: float, width_in: float, count: int, van_width_in: float = VAN_WIDTH_IN
) -> float:
    """Linear feet of trailer floor for `count` copies of one footprint,
    floor-loaded single-high (spec §2.3): try both orientations across
    the van, take the one with more pallets per row; on a tie, the
    orientation with the shorter row depth wins."""
    per_row_width_across = van_width_in // width_in
    depth_width_across = length_in
    per_row_length_across = van_width_in // length_in
    depth_length_across = width_in

    if per_row_width_across > per_row_length_across:
        per_row, row_depth_in = per_row_width_across, depth_width_across
    elif per_row_length_across > per_row_width_across:
        per_row, row_depth_in = per_row_length_across, depth_length_across
    else:
        per_row = per_row_width_across
        row_depth_in = min(depth_width_across, depth_length_across)

    rows = math.ceil(count / per_row)
    linear_ft = rows * row_depth_in / 12
    return round_half_up(linear_ft, 1)
