"""Column and two-block layer families (spec §5.2, families 1 and 2).

All lengths are integer units (micrometres); all public functions accept
and return Python ints (numpy scalars at the raster-point boundary are
cast by `homogeneous_rects`).
"""

import numpy as np

from palletopt_solver.geometry import Layout, Rect, homogeneous_rects


def column_layout(Lc: int, Wc: int, a: int, b: int) -> Layout | None:
    """Family 1: `g0(Lc, Wc)` as a grid from the origin. `None` if the
    footprint doesn't fit (count 0)."""
    rects = homogeneous_rects(Lc, Wc, a, b, 0, 0)
    if not rects:
        return None
    return Layout("column", tuple(rects))


def two_block_layout(
    Lc: int, Wc: int, a: int, b: int, Rx: np.ndarray, Ry: np.ndarray
) -> Layout | None:
    """Family 2: one straight cut at a raster position, each side filled
    homogeneously. Evaluates all interior vertical cuts (`Rx` ascending)
    then all interior horizontal cuts (`Ry` ascending); the best total
    wins with strict `>`, so the first-found maximum is kept. `None` if
    the best total is 0."""
    best_total = 0
    best_rects: list[Rect] | None = None

    for x in Rx:
        x = int(x)
        if not (0 < x < Lc):
            continue
        left = homogeneous_rects(x, Wc, a, b, 0, 0)
        right = homogeneous_rects(Lc - x, Wc, a, b, x, 0)
        total = len(left) + len(right)
        if total > best_total:
            best_total = total
            best_rects = left + right

    for y in Ry:
        y = int(y)
        if not (0 < y < Wc):
            continue
        bottom = homogeneous_rects(Lc, y, a, b, 0, 0)
        top = homogeneous_rects(Lc, Wc - y, a, b, 0, y)
        total = len(bottom) + len(top)
        if total > best_total:
            best_total = total
            best_rects = bottom + top

    if best_total == 0 or best_rects is None:
        return None
    return Layout("two_block", tuple(best_rects))
