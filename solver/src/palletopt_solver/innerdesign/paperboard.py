"""Folding-carton inner geometry: inside/outside dims, blank layout, board weight.

Integer micrometres/milligrams throughout (see `units.py`). Formulas are
spec §4.4's inside->outside->blank table; `casedesign.board.board_weight_mg`
supplies the rounding for board weight so it matches the case-level
calculation exactly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from palletopt_solver.casedesign.board import board_weight_mg

# TODO(I1/reviewer): reconcile with innerdesign.models.InnerStyle once I1 lands.
InnerStyle = Literal["rte", "ste", "seal_end", "auto_bottom"]

DERIVED_STYLES = frozenset({"seal_end", "auto_bottom"})


def inner_outside_um(inside: tuple[int, int, int], caliper_um: int) -> tuple[int, int, int]:
    """Outside dims: `+2t` per axis (§4.4, C1), no rounding."""
    t2 = 2 * caliper_um
    return (inside[0] + t2, inside[1] + t2, inside[2] + t2)


def inner_inside_from_outside_um(outside: tuple[int, int, int], caliper_um: int) -> tuple[int, int, int]:
    """Inverse of `inner_outside_um`. An axis may come back ≤ 0; rejecting
    that is the caller's job."""
    t2 = 2 * caliper_um
    return (outside[0] - t2, outside[1] - t2, outside[2] - t2)


def inner_blank_um(
    style: InnerStyle,
    inside: tuple[int, int, int],
    caliper_um: int,
    glue_um: int,
    tuck_um: int,
) -> tuple[int, int]:
    """Blank length/height for the four folding-carton styles (§4.4 table)."""
    length_in, width_in, height_in = inside
    t = caliper_um
    blank_length = 2 * length_in + 2 * width_in + 4 * t + glue_um
    if style in ("rte", "ste"):
        blank_height = height_in + 2 * width_in + 3 * t + 2 * tuck_um
    elif style == "seal_end":
        blank_height = height_in + 2 * width_in + 3 * t
    elif style == "auto_bottom":
        blank_height = height_in + 2 * width_in + 3 * t + tuck_um
    else:
        raise ValueError(f"unknown inner style: {style!r}")
    return (blank_length, blank_height)


def inner_board_mg(blank: tuple[int, int], grammage_gsm: float) -> int:
    """Blank board weight via `casedesign.board.board_weight_mg`, zero dividers."""
    return board_weight_mg(blank, grammage_gsm, 0, 0.0)


@dataclass(frozen=True)
class DerivedInner:
    """A fully derived inner carton: dims, blank, board area/weight, gross weight."""

    inside: tuple[int, int, int]
    outside: tuple[int, int, int]
    blank: tuple[int, int]
    area_um2: int
    board_mg: int
    gross_mg: int


def derive_inner(
    inside: tuple[int, int, int],
    units: int,
    unit_mg: int,
    style: InnerStyle,
    caliper_um: int,
    grammage_gsm: float,
    glue_um: int,
    tuck_um: int,
) -> DerivedInner:
    """Derive outside dims, blank, board weight and gross weight for an inner.

    Inner gross = units × product weight + inner board weight (§4.4).
    """
    outside = inner_outside_um(inside, caliper_um)
    blank = inner_blank_um(style, inside, caliper_um, glue_um, tuck_um)
    area_um2 = blank[0] * blank[1]
    board_mg = inner_board_mg(blank, grammage_gsm)
    gross_mg = units * unit_mg + board_mg
    return DerivedInner(
        inside=inside,
        outside=outside,
        blank=blank,
        area_um2=area_um2,
        board_mg=board_mg,
        gross_mg=gross_mg,
    )
