"""US-unit conversions for shipping estimates (spec §2.1).

Carriers rate in inches and pounds; the app's wire stays mm/kg. Every
dimension rounds UP to the whole inch (C1): it never under-quotes, and it
matches USPS's 2026 rule. The tiny epsilon keeps exact inch values exact
(1219.2 mm is 48 in, not 49) despite float noise.
"""

import math

MM_PER_IN = 25.4
KG_PER_LB = 0.45359237
IN3_PER_FT3 = 1728
_EPS = 1e-9


def inch_up(mm: float) -> int:
    """Whole inches, rounded up: `ceil(mm / 25.4 - 1e-9)`."""
    return math.ceil(mm / MM_PER_IN - _EPS)


def lb(kg: float) -> float:
    """Exact pound value of a kilogram weight (not rounded)."""
    return kg / KG_PER_LB


def lb_up(pounds: float) -> int:
    """Whole pounds, rounded up, with the same float-noise epsilon."""
    return math.ceil(pounds - _EPS)


def sorted_dims_in(length_mm: float, width_mm: float, height_mm: float) -> tuple[int, int, int]:
    """The three dimensions in whole inches (rounded up), longest first."""
    a, b, c = sorted((inch_up(length_mm), inch_up(width_mm), inch_up(height_mm)), reverse=True)
    return a, b, c


def length_plus_girth(dims_in: tuple[int, int, int]) -> int:
    """Longest side + 2 x (the other two), from longest-first dims."""
    longest, second, third = dims_in
    return longest + 2 * (second + third)
