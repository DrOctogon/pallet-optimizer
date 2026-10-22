"""Case geometry: inside/outside allowances, rounding, blank sizes, board
area/weight and gross weight (Phase 2 spec §4.3).

All inputs and outputs are pure integer micrometres (µm) for lengths and
milligrams (mg) for weights, quantized once at the caller's boundary via
``palletopt_solver.units.q``/``qw``. This module does no I/O and holds no
state; signatures take primitive tuples per the Wave A controller ruling, not
slice-1 or P1 models.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

# length_t, width_t, height_t allowance multiples (may be fractional).
Allowances = tuple[float, float, float]

Style = Literal["RSC", "FOL", "Wrap"]


def _round_up(value: int, rounding_um: int) -> int:
    """Round ``value`` up to the next multiple of ``rounding_um``.

    ``rounding_um <= 0`` means "no rounding" and returns ``value`` unchanged.
    """
    if rounding_um <= 0:
        return value
    return -(-value // rounding_um) * rounding_um


def outside_um(
    inside: tuple[int, int, int],
    allow: Allowances,
    caliper_um: int,
    rounding_um: int,
) -> tuple[int, int, int]:
    """Inside -> outside dims: add ``t × caliper`` per axis, then round up.

    Allowance multiples may be fractional, so the per-axis addition is
    ``round(allow[axis] × caliper_um)`` µm before rounding to
    ``rounding_um`` (0 = no rounding). Only outside is rounded; inside stays
    exact.
    """
    result = tuple(
        _round_up(inside[axis] + round(allow[axis] * caliper_um), rounding_um) for axis in range(3)
    )
    return (result[0], result[1], result[2])


def inside_from_outside_um(
    outside: tuple[int, int, int],
    allow: Allowances,
    caliper_um: int,
) -> tuple[int, int, int]:
    """Outside -> inside dims, the inverse addition with no rounding.

    May return values <= 0; the caller handles that case.
    """
    result = tuple(outside[axis] - round(allow[axis] * caliper_um) for axis in range(3))
    return (result[0], result[1], result[2])


def blank_um(
    style: Style,
    inside: tuple[int, int, int],
    caliper_um: int,
    joint_um: int,
    gap_um: int,
) -> tuple[int, int]:
    """Flat blank (sheet) size for ``style``, per spec §4.3's formulas."""
    length_in, width_in, height_in = inside
    t = caliper_um
    g = joint_um
    s = gap_um

    if style == "RSC":
        blank_length = 2 * length_in + 2 * width_in + 4 * t + g
        blank_height = height_in + width_in + 2 * t - s
    elif style == "FOL":
        blank_length = 2 * length_in + 2 * width_in + 4 * t + g
        blank_height = height_in + 2 * width_in + 3 * t - 2 * s
    elif style == "Wrap":
        blank_length = 2 * width_in + 2 * height_in + 4 * t + g
        blank_height = length_in + min(width_in, height_in) + 2 * t - s
    else:
        raise ValueError(f"unknown case style: {style!r}")

    return (blank_length, blank_height)


def divider_area_um2(nx: int, ny: int, inside: tuple[int, int, int]) -> int:
    """Total divider board area: ``(nx-1)·W·H + (ny-1)·L·H`` in µm²."""
    length_in, width_in, height_in = inside
    return (nx - 1) * width_in * height_in + (ny - 1) * length_in * height_in


def board_weight_mg(
    blank: tuple[int, int],
    grammage_gsm: float,
    divider_area_um2: int,
    divider_gsm: float,
) -> int:
    """Case board weight: blank area + divider area, each at its grammage.

    Each part is ``round(area_m2 × gsm × 1000)`` mg, then summed.
    """
    blank_area_um2 = blank[0] * blank[1]
    board_part_mg = round(blank_area_um2 / 1e12 * grammage_gsm * 1000)
    divider_part_mg = round(divider_area_um2 / 1e12 * divider_gsm * 1000)
    return board_part_mg + divider_part_mg


@dataclass(frozen=True)
class CaseParams:
    """Everything `derive_case` needs, built by P6 from CaseSpec/LibraryCase."""

    style: Style
    caliper_um: int
    grammage_gsm: float
    allow: Allowances
    joint_um: int
    gap_um: int
    rounding_um: int
    dividers_on: bool
    divider_um: int
    divider_gsm: float
    nx: int
    ny: int


@dataclass(frozen=True)
class DerivedCase:
    """A fully derived case: dims, blank, board area/weight, gross weight."""

    inside: tuple[int, int, int]
    outside: tuple[int, int, int]
    blank: tuple[int, int]
    board_area_um2: int
    board_mg: int
    gross_mg: int


def derive_case(
    inside: tuple[int, int, int],
    units: int,
    unit_mg: int,
    spec_params: CaseParams,
) -> DerivedCase:
    """Derive outside dims, blank, board area/weight and gross weight."""
    outside = outside_um(inside, spec_params.allow, spec_params.caliper_um, spec_params.rounding_um)
    blank = blank_um(
        spec_params.style,
        inside,
        spec_params.caliper_um,
        spec_params.joint_um,
        spec_params.gap_um,
    )

    divider_area = divider_area_um2(spec_params.nx, spec_params.ny, inside) if spec_params.dividers_on else 0
    board_area_um2 = blank[0] * blank[1] + divider_area
    board_mg = board_weight_mg(blank, spec_params.grammage_gsm, divider_area, spec_params.divider_gsm)
    gross_mg = units * unit_mg + board_mg

    return DerivedCase(
        inside=inside,
        outside=outside,
        blank=blank,
        board_area_um2=board_area_um2,
        board_mg=board_mg,
        gross_mg=gross_mg,
    )
