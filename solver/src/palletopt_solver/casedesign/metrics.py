"""Case Designer metrics and ranking (spec §5.5, §1 criterion 5).

Pure functions on primitive inputs (ints/floats/tuples/strings); no P1 model
imports, so Wave A tasks stay decoupled (see global-constraints.md).
"""

from collections.abc import Sequence

#: Ordered per the interface contract: HEAVY_CASE, DERIVED_BLANK, PALLET_NOT_PROVEN.
HEAVY_CASE = "HEAVY_CASE"
DERIVED_BLANK = "DERIVED_BLANK"
PALLET_NOT_PROVEN = "PALLET_NOT_PROVEN"

WRAP_STYLE = "wrap"

# Area m^2 = area um^2 / (1000 um/mm * 1000 mm/m)^2.
_UM2_PER_M2 = 1_000_000_000_000
# Weight g = weight mg / 1000.
_MG_PER_G = 1000


def case_fill(units: int, p_um: tuple[int, int, int], inside_um: tuple[int, int, int]) -> float:
    """Fraction of inside volume filled by `units` copies of the product.

    `case_fill = units * product volume / inside volume` (spec §5.5), rounded to 6 dp.
    """
    product_volume = p_um[0] * p_um[1] * p_um[2]
    inside_volume = inside_um[0] * inside_um[1] * inside_um[2]
    return round(units * product_volume / inside_volume, 6)


def per_unit_area_m2(board_area_um2: float, units: int) -> float:
    """Board area per unit, in m^2, rounded to 6 dp."""
    return round((board_area_um2 / _UM2_PER_M2) / units, 6)


def per_unit_weight_g(board_mg: float, units: int) -> float:
    """Board weight per unit, in grams, rounded to 6 dp."""
    return round((board_mg / units) / _MG_PER_G, 6)


def sort_key(
    units_per_pallet: int, case_fill: float, area_per_unit: float, key: str
) -> tuple[int, float, float, str]:
    """Ascending sort key matching the §5.5 order: units per pallet desc, case
    fill desc, board area per unit asc, then the canonical key asc.
    """
    return (-units_per_pallet, -case_fill, area_per_unit, key)


def _dominates(a: tuple[int, float, float], b: tuple[int, float, float]) -> bool:
    """True iff `a` Pareto-dominates `b` on (units up, fill up, area/unit down).

    Requires >= on all three axes and a strict improvement on at least one;
    equal points do not dominate each other (spec §1 criterion 5).
    """
    units_a, fill_a, area_a = a
    units_b, fill_b, area_b = b
    at_least_as_good = units_a >= units_b and fill_a >= fill_b and area_a <= area_b
    strictly_better = units_a > units_b or fill_a > fill_b or area_a < area_b
    return at_least_as_good and strictly_better


def pareto_flags(points: Sequence[tuple[int, float, float]]) -> list[bool]:
    """Best-trade-off flag per point: True iff no other point dominates it."""
    flags = []
    for i, point in enumerate(points):
        dominated = any(_dominates(other, point) for j, other in enumerate(points) if j != i)
        flags.append(not dominated)
    return flags


def warnings(gross_mg: float, warn_kg: float, style: str, proven: bool) -> list[str]:
    """Per-candidate warnings, in order: HEAVY_CASE, DERIVED_BLANK, PALLET_NOT_PROVEN."""
    result = []
    if gross_mg / 1_000_000 > warn_kg:
        result.append(HEAVY_CASE)
    if style == WRAP_STYLE:
        result.append(DERIVED_BLANK)
    if not proven:
        result.append(PALLET_NOT_PROVEN)
    return result
