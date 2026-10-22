"""Raster-point and bounds primitives for layer search (spec §5.2).

The normal-pattern principle says an optimal packing exists with every
item corner at a "raster" coordinate `r*a + s*b` for non-negative integers
r, s. These functions build that point set and the simple bounds derived
from it. All lengths are integer units (micrometres); all public functions
accept and return Python ints (numpy scalars are cast at the boundary).
"""

import numpy as np


def raster_points(D: int, a: int, b: int) -> np.ndarray:
    """Sorted unique raster points `{r*a + s*b <= D : r, s >= 0 integers}`.

    Uses one generator when `a == b` (the single-generator point set is
    already what the two-generator loop would produce, but skip the
    redundant `b` sweep for clarity and speed). Never allocates an array
    indexed by D: the point set is bounded by D/min(a, b) + 1, far smaller
    than D for realistic case/pallet sizes.

    Raises `ValueError` if `a <= 0` or `b <= 0` (defence in depth):
    `a == 0` would make the `r` loop never terminate (`r * a` stays 0
    forever), the exact failure mode `limits.check_problem_size` and
    `models.Case`'s `ge=1` mm floor exist to keep unreachable from the
    API, but a direct caller (tests, future code) should get a clear
    error instead of an infinite loop.
    """
    if a <= 0 or b <= 0:
        raise ValueError(f"raster_points requires a > 0 and b > 0, got a={a}, b={b}")
    points: set[int] = set()
    r = 0
    while r * a <= D:
        base = r * a
        if a == b:
            points.add(base)
        else:
            s = 0
            while base + s * b <= D:
                points.add(base + s * b)
                s += 1
        r += 1
    return np.array(sorted(points), dtype=np.int64)


def floor_index(R: np.ndarray, v: int) -> int:
    """Index of the largest raster point in R that is <= v."""
    return int(np.searchsorted(R, v, side="right") - 1)


def upper_bound(Lc: int, Wc: int, a: int, b: int) -> int:
    """`floor(Lc* . Wc* / (a*b))` where `Lc* = max R(Lc)`, `Wc* = max R(Wc)`."""
    lc_star = int(raster_points(Lc, a, b)[-1])
    wc_star = int(raster_points(Wc, a, b)[-1])
    return (lc_star * wc_star) // (a * b)


def homogeneous_count(x: int, y: int, a: int, b: int) -> int:
    """`g0(x, y) = max(floor(x/a)*floor(y/b), floor(x/b)*floor(y/a))`."""
    return max((x // a) * (y // b), (x // b) * (y // a))
