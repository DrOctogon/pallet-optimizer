"""Largest-fully-covered-rectangle computation for the mixed-pallet
solver's support-aware `stack` plans (task S7, R25 step 2).

`largest_covered_rect(rects)` returns the largest-area axis-aligned
rectangle that is 100% covered by the union of `rects` -- a set of
disjoint (never-overlapping, as placements within one layer always are)
axis-aligned rectangles, e.g. the flush cases of a pallet's current top
layer. Used as the "support region" that any layer continuing that
pallet may be packed into: every placement inside the returned rect is
then supported by construction (its whole footprint lies within the
union of the flush rects).

Integer micrometres throughout; no floats, no epsilons. The classic
"maximal rectangle in a binary matrix" algorithm (per-column running
height + stack-based histogram scan), adapted for non-uniform row/column
sizes: coordinates are compressed to the distinct x/y edges of `rects`,
giving a grid whose cells are each either fully covered or fully
uncovered (by construction of the compression), then the stack scan
tracks real micrometre heights/widths instead of cell counts, so ties in
*index* span never get confused with ties in real area -- a column whose
covered run is "2 short rows" and one whose run is "1 tall row" can have
equal real height even though their cell counts differ, and the scan
must still pick the correct real area, not go by cell-count area.

Deterministic: rows are scanned low-y to high-y, columns low-x to
high-x, and the first candidate to strictly beat the running best area
wins ties -- a fixed, reproducible scan order, not a tie-break rule a
caller needs to know about (`stack.py`'s own candidate selection has its
own explicit tie-break on top of whatever single rect this returns).
"""

import bisect
from collections.abc import Sequence

from palletopt_solver.mixed.geom import Rect


def largest_covered_rect(rects: Sequence[Rect]) -> Rect | None:
    """The largest-area rect fully covered by the union of `rects`, or
    `None` if `rects` is empty. `rects` must be pairwise disjoint (never
    overlapping) -- true of flush placements within one layer, which
    never overlap each other."""
    if not rects:
        return None

    xs = sorted({r.x for r in rects} | {r.x + r.dx for r in rects})
    ys = sorted({r.y for r in rects} | {r.y + r.dy for r in rects})
    nx, ny = len(xs) - 1, len(ys) - 1
    if nx <= 0 or ny <= 0:
        return None

    # covered[i][j] is True iff the cell spanning (xs[i], xs[i+1]) x
    # (ys[j], ys[j+1]) is inside some rect -- true for the whole cell or
    # none of it, since the compression used exactly the rects' own
    # edges, so no rect boundary ever falls strictly inside a cell.
    covered: list[list[bool]] = [[False] * ny for _ in range(nx)]
    for r in rects:
        xi0 = bisect.bisect_left(xs, r.x)
        xi1 = bisect.bisect_left(xs, r.x + r.dx)
        yi0 = bisect.bisect_left(ys, r.y)
        yi1 = bisect.bisect_left(ys, r.y + r.dy)
        if xi1 <= xi0 or yi1 <= yi0:
            continue
        fill = [True] * (yi1 - yi0)
        for i in range(xi0, xi1):
            covered[i][yi0:yi1] = fill

    widths = [xs[i + 1] - xs[i] for i in range(nx)]
    width_prefix = [0] * (nx + 1)
    for i in range(nx):
        width_prefix[i + 1] = width_prefix[i] + widths[i]

    best_area = 0
    best_rect: Rect | None = None
    running_height = [0] * nx  # real micrometre height of the covered run ending at this row

    for j in range(ny):
        row_height = ys[j + 1] - ys[j]
        baseline = ys[j + 1]
        for i in range(nx):
            running_height[i] = running_height[i] + row_height if covered[i][j] else 0

        # Stack-based largest-rectangle-in-histogram scan (LeetCode 84),
        # with widths summed from `width_prefix` (real micrometres)
        # rather than counted as column indices, and heights already in
        # real micrometres (see `running_height` above) -- see this
        # module's docstring for why real units, not cell counts, are
        # required for a correct answer under non-uniform row/column
        # sizes.
        stack: list[int] = []
        for i in range(nx + 1):
            h = running_height[i] if i < nx else 0
            while stack and running_height[stack[-1]] >= h:
                top = stack.pop()
                height = running_height[top]
                left = stack[-1] if stack else -1
                width = width_prefix[i] - width_prefix[left + 1]
                area = height * width
                if height > 0 and area > best_area:
                    best_area = area
                    x0, x1 = xs[left + 1], xs[i]
                    y1 = baseline
                    y0 = baseline - height
                    best_rect = Rect(x=x0, y=y0, dx=x1 - x0, dy=y1 - y0)
            stack.append(i)

    return best_rect
