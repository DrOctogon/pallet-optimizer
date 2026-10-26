"""Layer-layout geometry primitives (spec §5.2): rectangles, homogeneous
grid fill, overlap/bounds checks, and the `Layout` value object shared by
every family search. All lengths are integer units (micrometres); all
public functions accept and return Python ints.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from palletopt_solver.models import Family

Rect = tuple[int, int, int, int]  # (x, y, dx, dy)


def bbox(rects: Sequence[Rect]) -> tuple[int, int, int, int]:
    """(xmin, ymin, xmax, ymax) of `rects`. Raises ValueError if empty."""
    xmin = min(r[0] for r in rects)
    ymin = min(r[1] for r in rects)
    xmax = max(r[0] + r[2] for r in rects)
    ymax = max(r[1] + r[3] for r in rects)
    return (xmin, ymin, xmax, ymax)


@dataclass(frozen=True)
class Layout:
    family: Family
    rects: tuple[Rect, ...]

    @property
    def count(self) -> int:
        return len(self.rects)

    def bbox(self) -> tuple[int, int, int, int]:
        """(xmin, ymin, xmax, ymax) of all rects."""
        return bbox(self.rects)

    def normalized(self) -> tuple[Rect, ...]:
        """Translated so bbox min is (0, 0), sorted lexicographically by
        (x, y, dx, dy)."""
        xmin, ymin, _, _ = self.bbox()
        translated = [(r[0] - xmin, r[1] - ymin, r[2], r[3]) for r in self.rects]
        return tuple(sorted(translated))

    def translated(self, ox: int, oy: int) -> "Layout":
        return Layout(
            self.family,
            tuple((r[0] + ox, r[1] + oy, r[2], r[3]) for r in self.rects),
        )


def rects_overlap(r: Rect, s: Rect) -> bool:
    """True iff r and s share positive area (edge/corner touches don't count)."""
    rx, ry, rdx, rdy = r
    sx, sy, sdx, sdy = s
    ox = min(rx + rdx, sx + sdx) - max(rx, sx)
    oy = min(ry + rdy, sy + sdy) - max(ry, sy)
    return ox > 0 and oy > 0


def bridged_rect_count(layer_a: Sequence[Rect], layer_b: Sequence[Rect]) -> int:
    """Count B footprints overlapping at least two A entries, exactly.

    Compare integer interval endpoints in bounded row chunks. This is the same
    positive-area test as rects_overlap, including edges and degenerate rects.
    Form endpoints as Python ints first: int64 suffices for production geometry;
    object arrays preserve the public Python-int domain beyond int64 as well.
    """
    if len(layer_a) < 2 or not layer_b:
        return 0

    def endpoints(rects):
        bounds = [(x, y, x + dx, y + dy) for x, y, dx, dy in rects]
        try:
            return np.asarray(bounds, dtype=np.int64)
        except OverflowError:
            return np.asarray(bounds, dtype=object)

    a = endpoints(layer_a)
    b = endpoints(layer_b)
    bridged = 0
    for start in range(0, len(b), 128):
        rows = b[start : start + 128]
        # min(end) > max(start) avoids subtraction overflow and is exactly
        # equivalent to rects_overlap's min(end) - max(start) > 0.
        overlaps = np.minimum(rows[:, None, 2], a[None, :, 2]) > np.maximum(rows[:, None, 0], a[None, :, 0])
        overlaps &= np.minimum(rows[:, None, 3], a[None, :, 3]) > np.maximum(rows[:, None, 1], a[None, :, 1])
        bridged += int(np.count_nonzero(np.count_nonzero(overlaps, axis=1) >= 2))
    return bridged


def overlap_area(r: Rect, s: Rect) -> int:
    rx, ry, rdx, rdy = r
    sx, sy, sdx, sdy = s
    ox = max(0, min(rx + rdx, sx + sdx) - max(rx, sx))
    oy = max(0, min(ry + rdy, sy + sdy) - max(ry, sy))
    return int(ox * oy)


def assert_valid_layout(rects: list[Rect] | tuple[Rect, ...], Lc: int, Wc: int) -> None:
    """Raise AssertionError if any rect is out of [0, Lc] x [0, Wc] bounds
    or any pair overlaps with positive area. O(n^2); fine for n <= ~2000."""
    for x, y, dx, dy in rects:
        assert x >= 0 and y >= 0 and x + dx <= Lc and y + dy <= Wc, (
            f"rect {(x, y, dx, dy)} out of bounds for container ({Lc}, {Wc})"
        )
    n = len(rects)
    for i in range(n):
        for j in range(i + 1, n):
            assert not rects_overlap(rects[i], rects[j]), f"rects overlap: {rects[i]} and {rects[j]}"


def homogeneous_rects(x: int, y: int, a: int, b: int, ox: int = 0, oy: int = 0) -> list[Rect]:
    """A homogeneous grid of a*b (or b*a) cells achieving `homogeneous_count`,
    placed from origin (ox, oy). On a tie, `a` runs along x. Row-major order:
    x outer (ascending), y inner (ascending)."""
    count_a_along_x = (x // a) * (y // b)
    count_b_along_x = (x // b) * (y // a)
    if count_a_along_x >= count_b_along_x:
        dx, dy = a, b
    else:
        dx, dy = b, a
    nx = x // dx
    ny = y // dy
    rects: list[Rect] = []
    for ix in range(nx):
        xpos = int(ox) + ix * dx
        for iy in range(ny):
            ypos = int(oy) + iy * dy
            rects.append((int(xpos), int(ypos), int(dx), int(dy)))
    return rects
