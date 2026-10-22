"""Unit quantization: the solver works in integer micrometres/milligrams
internally and converts to/from the mm/kg wire units at its boundary.
"""


def q(mm: float) -> int:
    """Quantize a millimetre length to integer micrometres."""
    return int(round(mm * 1000))


def qw(kg: float) -> int:
    """Quantize a kilogram weight to integer milligrams."""
    return int(round(kg * 1_000_000))


def mm(um: int) -> float:
    """Convert integer micrometres back to millimetres."""
    return um / 1000


def kg(mg: int) -> float:
    """Convert integer milligrams back to kilograms."""
    return mg / 1_000_000
