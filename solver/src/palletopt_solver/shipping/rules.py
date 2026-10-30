"""Dated shipping rules (spec §2.4, C2).

Carriers change divisors and thresholds every year (USPS went from 166 to
139 on 2026-07-12), so every value lives here as data with a source, not
inline in the estimate code. Estimate code reads ONLY these fields.

Adding a year: copy `RULES_2026`, change what changed, set
`effective_from`, update `sources`, and append it to `_ALL`.
"""

from dataclasses import dataclass, field
from datetime import date

_USPS_DIM = "https://about.usps.com/postal-bulletin/2026/pb22705/html/updt_001.htm"
_USPS_QSG = "https://pe.usps.com/QSG_Archive/PDF/QSG_Archive_20260406/Q120.pdf"
_USPS_DMM = "https://pe.usps.com/Archive/PDF/DMMArchive20260406/253.pdf"
_USPS_FEES = "https://www.usps.com/business/verify-postage.htm"
_USPS_OVERSIZE = "https://assets.ups.com/adobe/assets/urn:aaid:aem:1ac32b4c-735b-473a-b218-97bcbb5d3ebf/original/as/Mail-Innovations-Surcharges"
_FEDEX_DIM = "https://www.fedex.com/en-us/shipping/packaging/what-is-dimensional-weight.html"
_FEDEX_GROUND = "https://www.fedex.com/en-us/shipping/ground.html"
_FEDEX_AH = (
    "https://www.fedex.com/content/dam/fedex/us-united-states/services/surcharge_and_fee_changes_2026.pdf"
)
_UPS_DIM = "https://www.ups.com/us/en/support/shipping-support/shipping-dimensions-weight"
_UPS_AH = "https://www.ups.com/us/en/support/shipping-support/shipping-dimensions-weight/avoid-additional-shipping-fees"
_UPS_MAX = "https://www.ups.com/assets/resources/media/additional_charges_daily.pdf"
_NMFTA = "https://nmfta.org/wp-content/media/2026/01/FCDC-Procedures-2026.pdf"
_ESTES_VOL = "https://www.estes-express.com/resources/what-is/ltl-freight-shipping"
_CONTROLLER = "controller default, spec 2026-10-29-shipping-quotes-design.md §1.3/§2.3"


@dataclass(frozen=True)
class FedExRules:
    dim_divisor: int
    ah_longest_in: int
    ah_second_in: int
    ah_weight_lb: int
    ah_length_girth_in: int
    over_max_weight_lb: int
    over_max_length_in: int
    over_max_length_girth_in: int


@dataclass(frozen=True)
class UpsRules:
    dim_divisor: int
    ah_longest_in: int
    ah_second_in: int
    ah_weight_lb: int
    ah_cube_in3: int
    large_length_girth_in: int
    large_length_in: int
    large_cube_in3: int
    large_weight_lb: int
    large_min_billable_lb: int
    over_max_weight_lb: int
    over_max_length_in: int
    over_max_length_girth_in: int


@dataclass(frozen=True)
class UspsRules:
    dim_divisor: int
    dim_threshold_in3: int
    dim_cap_lb: int
    max_weight_lb: int
    max_length_girth_in: int
    oversize_above_in: int  # oversize when above this and <= max_length_girth_in
    nonstd_length_above_in: int  # 22 < longest <= 30
    nonstd_length_upper_in: int  # longest > 30 is the higher band
    nonstd_volume_in3: int  # > 2 ft3


@dataclass(frozen=True)
class FreightRules:
    # NMFC 13-band density scale: (upper bound exclusive, class) in ascending
    # density order, then `top_class` for density >= the last upper bound.
    nmfc_bands: tuple[tuple[float, str], ...]
    nmfc_top_class: str
    volume_ltl_linear_ft: float
    ftl_suggest_pallets: int
    ftl_suggest_lb: int
    trucks_load_vehicle_max_footprints: int
    van_preset_key: str


@dataclass(frozen=True)
class RuleSet:
    effective_from: date
    fedex: FedExRules
    ups: UpsRules
    usps: UspsRules
    freight: FreightRules
    # dotted field path -> (source URL or note, date checked/effective)
    sources: dict[str, tuple[str, str]] = field(default_factory=dict)


RULES_2026 = RuleSet(
    effective_from=date(2026, 7, 12),
    fedex=FedExRules(
        dim_divisor=139,
        ah_longest_in=48,
        ah_second_in=30,
        ah_weight_lb=50,
        ah_length_girth_in=105,
        over_max_weight_lb=150,
        over_max_length_in=108,
        over_max_length_girth_in=165,
    ),
    ups=UpsRules(
        dim_divisor=139,
        ah_longest_in=48,
        ah_second_in=30,
        ah_weight_lb=50,
        ah_cube_in3=10368,
        large_length_girth_in=130,
        large_length_in=96,
        large_cube_in3=17280,
        large_weight_lb=110,
        large_min_billable_lb=90,
        over_max_weight_lb=150,
        over_max_length_in=108,
        over_max_length_girth_in=165,
    ),
    usps=UspsRules(
        dim_divisor=139,
        dim_threshold_in3=1728,
        dim_cap_lb=70,
        max_weight_lb=70,
        max_length_girth_in=130,
        oversize_above_in=108,
        nonstd_length_above_in=22,
        nonstd_length_upper_in=30,
        nonstd_volume_in3=3456,
    ),
    freight=FreightRules(
        nmfc_bands=(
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
        ),
        nmfc_top_class="50",
        volume_ltl_linear_ft=12.0,
        ftl_suggest_pallets=6,
        ftl_suggest_lb=10000,
        trucks_load_vehicle_max_footprints=8,
        van_preset_key="us-53-van",
    ),
    sources={
        "fedex.dim_divisor": (_FEDEX_DIM, "2026"),
        "fedex.ah_longest_in": (_FEDEX_AH, "2026-01-05"),
        "fedex.ah_second_in": (_FEDEX_AH, "2026-01-05"),
        "fedex.ah_weight_lb": (_FEDEX_AH, "2026-01-05"),
        "fedex.ah_length_girth_in": (_FEDEX_AH, "2026-01-05"),
        "fedex.over_max_weight_lb": (_FEDEX_GROUND, "2026"),
        "fedex.over_max_length_in": (_FEDEX_GROUND, "2026"),
        "fedex.over_max_length_girth_in": (_FEDEX_GROUND, "2026"),
        "ups.dim_divisor": (_UPS_DIM + " (daily/account rates; retail is 166)", "2026"),
        "ups.ah_longest_in": (_UPS_AH, "2026"),
        "ups.ah_second_in": (_UPS_AH, "2026"),
        "ups.ah_weight_lb": (_UPS_AH, "2026"),
        "ups.ah_cube_in3": (_UPS_AH, "2026"),
        "ups.large_length_girth_in": (_UPS_AH, "2026"),
        "ups.large_length_in": (_UPS_AH, "2026"),
        "ups.large_cube_in3": (_UPS_AH, "2026"),
        "ups.large_weight_lb": (_UPS_AH, "2026"),
        "ups.large_min_billable_lb": (_UPS_AH, "2026"),
        "ups.over_max_weight_lb": (_UPS_MAX, "2026"),
        "ups.over_max_length_in": (_UPS_MAX, "2026"),
        "ups.over_max_length_girth_in": (_UPS_MAX + " (daily rates: 165 in)", "2026"),
        "usps.dim_divisor": (_USPS_DIM, "2026-07-12"),
        "usps.dim_threshold_in3": (_USPS_DMM, "2026"),
        "usps.dim_cap_lb": (_USPS_QSG, "2026"),
        "usps.max_weight_lb": (_USPS_QSG, "2026"),
        "usps.max_length_girth_in": (
            _USPS_OVERSIZE + " (USPS interface page; partially verified)",
            "2026-10-04",
        ),
        "usps.oversize_above_in": (
            _USPS_OVERSIZE + " (USPS interface page; partially verified)",
            "2026-10-04",
        ),
        "usps.nonstd_length_above_in": (_USPS_FEES, "2026"),
        "usps.nonstd_length_upper_in": (_USPS_FEES, "2026"),
        "usps.nonstd_volume_in3": (_USPS_FEES, "2026"),
        "freight.nmfc_bands": (_NMFTA, "2025-07-19"),
        "freight.nmfc_top_class": (_NMFTA, "2025-07-19"),
        "freight.volume_ltl_linear_ft": (_ESTES_VOL + " (carrier-specific; advisory only)", "2026"),
        "freight.ftl_suggest_pallets": (_CONTROLLER, "2026-10-29"),
        "freight.ftl_suggest_lb": (_CONTROLLER, "2026-10-29"),
        "freight.trucks_load_vehicle_max_footprints": (_CONTROLLER + " (M-C2)", "2026-10-29"),
        "freight.van_preset_key": ("palletopt_solver.vehicle.presets", "2026-10-22"),
    },
)

_ALL: tuple[RuleSet, ...] = (RULES_2026,)

# A rule set older than this many days fails `test_rules_not_stale`, telling
# a developer to re-check carrier rules (spec §10 risk 3).
REVIEW_AFTER_DAYS = 400


def current_rules(today: date) -> RuleSet:
    """The newest rule set with `effective_from <= today`; the oldest one
    if `today` predates them all (there is only one in this phase)."""
    eligible = [r for r in _ALL if r.effective_from <= today]
    if not eligible:
        return min(_ALL, key=lambda r: r.effective_from)
    return max(eligible, key=lambda r: r.effective_from)
