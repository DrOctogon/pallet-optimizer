"""Unit quantization: the solver works in integer micrometres/milligrams
internally and converts to/from the mm/kg wire units at its boundary.

Dimensions quantize to the NEAREST unit (`q`, `qw`); upper limits quantize
DOWN (`q_floor`, `qw_floor`) so a limit with a sub-unit fraction (e.g.
400.9375 mm) can never be exceeded by a result built from whole units.
"""

import math
from decimal import Decimal


def q(mm: float) -> int:
    """Quantize a millimetre length to integer micrometres."""
    return int(round(mm * 1000))


def qw(kg: float) -> int:
    """Quantize a kilogram weight to integer milligrams."""
    return int(round(kg * 1_000_000))


def q_floor(mm: float) -> int:
    """Largest whole micrometre count not above `mm` (for upper limits).
    Decimal of the float's shortest repr, so float noise such as
    543.999 * 1000 == 543998.99999999994 does not lose a micrometre."""
    return math.floor(Decimal(repr(mm)) * 1000)


def qw_floor(kg: float) -> int:
    """Largest whole milligram count not above `kg` (for upper limits)."""
    return math.floor(Decimal(repr(kg)) * 1_000_000)


def mm(um: int) -> float:
    """Convert integer micrometres back to millimetres."""
    return um / 1000


def kg(mg: int) -> float:
    """Convert integer milligrams back to kilograms."""
    return mg / 1_000_000
