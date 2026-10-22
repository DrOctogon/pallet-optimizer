"""Five-block pinwheel and optimized-candidate search (spec §5.2, families
3 and 5). Families 3 and 5 share one five-block enumeration pass over
`(x1, x2, y1, y2)`: `x1 < x2` from interior `Rx` (`0 < x < Lc`), `y1 < y2`
from interior `Ry` (`0 < y < Wc`). Each cell partitions the container into
five blocks:

    B1=[0,x1]x[0,y2]  B2=[x1,Lc]x[0,y1]  B3=[x2,Lc]x[y1,Wc]
    B4=[0,x2]x[y2,Wc]  B5=[x1,x2]x[y1,y2]

Family 3 (pinwheel) values each block homogeneously (`homogeneous_count`);
family 5 (optimized) values each block via the guillotine table
(`table.value`). Enumeration iterates `x1` ascending, `x2` ascending; for
each `(x1, x2)` "row" all `(y1, y2)` pairs are evaluated at once
(vectorized meshgrid with a `Y1 < Y2` mask), first-found maximum in
row-major `(y1, y2)` order (`np.argmax` over the masked, flattened array
with masked-out cells at -1), strict `>` across rows.

Work budget (spec §5.2): `row_cells = m*(m-1)//2` (`m` = interior
y-raster count) is checked against the remaining budget *before* a row is
evaluated; exceeding it stops the search with `complete=False` rather than
raising. `cells_evaluated` only counts rows that were actually evaluated.

All lengths are integer units (micrometres); all public functions accept
and return Python ints. Never allocate an array indexed by a raw length —
every raster lookup here goes through `np.searchsorted` on `Rx`/`Ry`.
`GuillotineTable`'s committed interface (`.build`, `.value`, `.rects`,
`.Rx`, `.Ry`, `.best`) is used as-is; its internal DP array is not part of
that contract, so the optimized valuation matrix is built once by calling
`table.value` over the `Rx` x `Ry` grid rather than reaching into the
table's internals.
"""

from dataclasses import dataclass

import numpy as np

from palletopt_solver.geometry import Layout, Rect, homogeneous_rects
from palletopt_solver.guillotine import GuillotineTable
from palletopt_solver.raster import homogeneous_count  # noqa: F401  (see _g0_matrix)


@dataclass(frozen=True)
class FiveBlockResult:
    pinwheel: Layout | None
    optimized: Layout | None
    cells_evaluated: int
    complete: bool


def _floor_idx(R: np.ndarray, v):
    """Vectorized `raster.floor_index`: index of the largest element of
    `R` that is <= v (v may be a scalar or an ndarray)."""
    return np.searchsorted(R, v, side="right") - 1


def _g0_matrix(Rx: np.ndarray, Ry: np.ndarray, a: int, b: int) -> np.ndarray:
    """`homogeneous_count(Rx[i], Ry[j], a, b)` over the full raster grid,
    vectorized (same formula as `homogeneous_count`, broadcast)."""
    X = Rx[:, None]
    Y = Ry[None, :]
    return np.maximum((X // a) * (Y // b), (X // b) * (Y // a)).astype(np.int64)


def _table_value_matrix(table: GuillotineTable, Rx: np.ndarray, Ry: np.ndarray) -> np.ndarray:
    """`table.value(Rx[i], Ry[j])` over the full raster grid. `len(Rx) *
    len(Ry)` calls, built once (the table does not expose its DP array as
    part of its committed interface)."""
    return np.array(
        [[table.value(int(x), int(y)) for y in Ry] for x in Rx],
        dtype=np.int64,
    )


def _five_rects(block, Lc: int, Wc: int, x1: int, x2: int, y1: int, y2: int) -> list[Rect]:
    """The five block rectangles for partition `(x1, x2, y1, y2)`, built by
    `block(width, height, ox, oy) -> list[Rect]`."""
    return (
        block(x1, y2, 0, 0)
        + block(Lc - x1, y1, x1, 0)
        + block(Lc - x2, Wc - y1, x2, y1)
        + block(x2, Wc - y2, 0, y2)
        + block(x2 - x1, y2 - y1, x1, y1)
    )


def _row_total(G: np.ndarray, cols: tuple[int, int, int, int, int], iy: tuple) -> np.ndarray:
    """Sum of the five block values for one (x1, x2) pair over every (y1, y2) cell."""
    c_x1, c_lc_x1, c_lc_x2, c_x2, c_span = cols
    iy_y2, iy_y1, iy_wc_y1, iy_wc_y2, iy_span = iy
    return G[c_x1, iy_y2] + G[c_lc_x1, iy_y1] + G[c_lc_x2, iy_wc_y1] + G[c_x2, iy_wc_y2] + G[c_span, iy_span]


def five_block(
    Lc: int,
    Wc: int,
    a: int,
    b: int,
    Rx: np.ndarray,
    Ry: np.ndarray,
    table: GuillotineTable | None,
    budget: int,
) -> FiveBlockResult:
    x_interior = [int(x) for x in Rx if 0 < x < Lc]
    y_interior = [int(y) for y in Ry if 0 < y < Wc]
    if len(x_interior) < 2 or len(y_interior) < 2:
        return FiveBlockResult(None, None, 0, True)

    ys = np.array(y_interior, dtype=np.int64)
    m = len(ys)
    row_cells = m * (m - 1) // 2

    Y1, Y2 = np.meshgrid(ys, ys, indexing="ij")
    mask = Y1 < Y2
    y_span = np.where(mask, Y2 - Y1, 0)

    iy_y1 = _floor_idx(Ry, Y1)
    iy_y2 = _floor_idx(Ry, Y2)
    iy_wc_y1 = _floor_idx(Ry, Wc - Y1)
    iy_wc_y2 = _floor_idx(Ry, Wc - Y2)
    iy_span = _floor_idx(Ry, y_span)
    iy = (iy_y2, iy_y1, iy_wc_y1, iy_wc_y2, iy_span)

    G0 = _g0_matrix(Rx, Ry, a, b)
    Gopt = _table_value_matrix(table, Rx, Ry) if table is not None else None

    best_pin_total = 0
    best_pin_cells: tuple[int, int, int, int] | None = None
    best_opt_total = 0
    best_opt_cells: tuple[int, int, int, int] | None = None

    cells_evaluated = 0
    complete = True
    stopped = False

    for x1 in x_interior:
        if stopped:
            break
        for x2 in x_interior:
            if x2 <= x1:
                continue
            if cells_evaluated + row_cells > budget:
                complete = False
                stopped = True
                break

            ix_x1 = int(_floor_idx(Rx, x1))
            ix_lc_x1 = int(_floor_idx(Rx, Lc - x1))
            ix_lc_x2 = int(_floor_idx(Rx, Lc - x2))
            ix_x2 = int(_floor_idx(Rx, x2))
            ix_span = int(_floor_idx(Rx, x2 - x1))

            cols = (ix_x1, ix_lc_x1, ix_lc_x2, ix_x2, ix_span)
            masked_pin = np.where(mask, _row_total(G0, cols, iy), -1)
            idx = int(np.argmax(masked_pin))
            val = int(masked_pin.flat[idx])
            if val > best_pin_total:
                i1, i2 = divmod(idx, m)
                best_pin_total = val
                best_pin_cells = (x1, x2, int(ys[i1]), int(ys[i2]))

            if Gopt is not None:
                masked_opt = np.where(mask, _row_total(Gopt, cols, iy), -1)
                idx_opt = int(np.argmax(masked_opt))
                val_opt = int(masked_opt.flat[idx_opt])
                if val_opt > best_opt_total:
                    j1, j2 = divmod(idx_opt, m)
                    best_opt_total = val_opt
                    best_opt_cells = (x1, x2, int(ys[j1]), int(ys[j2]))

            cells_evaluated += row_cells

    pinwheel = None
    if best_pin_total > 0 and best_pin_cells is not None:
        x1, x2, y1, y2 = best_pin_cells
        rects = _five_rects(
            lambda w, h, ox, oy: homogeneous_rects(w, h, a, b, ox, oy), Lc, Wc, x1, x2, y1, y2
        )
        pinwheel = Layout("pinwheel", tuple(rects))

    optimized = None
    if table is not None and best_opt_total > 0 and best_opt_cells is not None:
        x1, x2, y1, y2 = best_opt_cells
        rects = _five_rects(lambda w, h, ox, oy: table.rects(w, h, ox, oy), Lc, Wc, x1, x2, y1, y2)
        optimized = Layout("optimized", tuple(rects))

    return FiveBlockResult(pinwheel, optimized, cells_evaluated, complete)
