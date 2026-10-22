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
with masked-out cells pushed below any real total), strict `>` across
rows.

Work budget (spec §5.2): `row_cells = m*(m-1)//2` (`m` = interior
y-raster count) is checked against the remaining budget *before* a row is
evaluated; exceeding it stops the search with `complete=False` rather than
raising. `cells_evaluated` only counts rows that were actually evaluated.
None of this budget/stop/order/tie-break machinery changes below; only how
the per-row block-value totals are *computed* changes (task 12 perf fix).

Per-row total: of the five gathers `G[col, iy_*]` that made up the old
per-(x1, x2) total, two columns (`ix_x1`, `ix_lc_x1`) depend only on `x1`
and two (`ix_lc_x2`, `ix_x2`) depend only on `x2`; only the fifth
(`ix_span`, from `x2 - x1`) is a genuine function of the pair. So:
  - the two x1-only terms are summed once per `x1`, outside the `x2` loop
    (`row_cells`-sized work saved `nx` times instead of `nx*(nx-1)/2`);
  - the two x2-only terms are served from a `(nx, m, m)` cache built with
    one vectorized gather per matrix *before* the loops, when
    `nx * m * m * 8` bytes (the cache's int64 footprint) is within
    `_CD_CACHE_BYTE_LIMIT`; above that bound the per-pair gather is used
    as before (same result, just not cached) so memory stays bounded on
    pathological (Lc, Wc, a, b) combinations;
  - the span term is always gathered per pair (it cannot be hoisted).
This cuts the dominant per-pair cost from five fancy-index gathers over
an m x m grid to one.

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

# `_g0_matrix` below reimplements `raster.homogeneous_count`'s formula
# vectorized (broadcast over the whole raster grid at once); it can't call
# the scalar version in a loop without losing the vectorization, so there
# is nothing to import here — the cross-reference is in prose only.

# ~200 MB: the (nx, m, m) int64 x2-only cache is skipped above this
# footprint and the per-pair gather is used instead (task 12 brief).
_CD_CACHE_BYTE_LIMIT = 200_000_000
_MASK_PENALTY = -(10**18)  # pushes masked (y1 >= y2) cells below any real total

# `m` (interior-y count) threshold at or below which `five_block`'s main
# loop uses the vectorized, x2-chunked block path instead of the original
# per-pair loop. Set by measurement (F-D fix round 1, nx = 1,216 — the
# largest legal long axis — with the whole BUDGET_CELLS share and a
# guillotine table): the per-pair loop costs 3.4–3.9 s at m = 12–19 and the
# vectorized path 0.7–1.4 s; the two cross at m ≈ 36 (1.63 vs 1.65 s), and
# above that the per-pair loop is faster because the budget caps its pair
# count. Both paths return identical results (same tie-break and budget
# accounting), so the threshold only affects speed.
_M_VECTORIZE_THRESHOLD = 36

# Max elements in one (chunk, m, m) int64 block of the vectorized pair path
# (~16 MB per array); bounds memory for any m the raster cap allows.
_CHUNK_ELEMS = 2_000_000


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


def _col_index_arrays(Rx: np.ndarray, Lc: int, x_arr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """`floor_index(Rx, x)` and `floor_index(Rx, Lc - x)` for every `x` in
    `x_arr`, vectorized once. `x1` and `x2` both index G through these same
    two formulas, so one call (over the shared interior-x raster) serves
    both roles."""
    return _floor_idx(Rx, x_arr), _floor_idx(Rx, Lc - x_arr)


def _cd_cache(
    G: np.ndarray,
    ix_arr: np.ndarray,
    ix_lc_arr: np.ndarray,
    iy_wc_y1: np.ndarray,
    iy_wc_y2: np.ndarray,
) -> np.ndarray:
    """`G[ix_lc(x2), iy_wc_y1] + G[ix(x2), iy_wc_y2]` for every candidate
    `x2` at once: shape `(nx, m, m)`, one pair of broadcast gathers instead
    of one pair per (x1, x2) pair that happens to share an x2."""
    return G[ix_lc_arr[:, None, None], iy_wc_y1[None, :, :]] + G[ix_arr[:, None, None], iy_wc_y2[None, :, :]]


def _best_in_chunk(
    ab: np.ndarray,
    cd_block: np.ndarray,
    span_block: np.ndarray,
    mask_add: np.ndarray,
    m: int,
) -> tuple[int, int, int, int]:
    """First-occurrence-of-maximum value and its `(x2_local, y1_idx,
    y2_idx)` within one `(chunk_len, m, m)` block of per-pair totals, in
    lex order (x2 ascending outer, then row-major `(y1, y2)` inner —
    `reshape(-1)` preserves exactly that order). `np.argmax` returns the
    first index on ties, matching the single-pair `argmax` tie-break this
    replaces.
    """
    totals = ab[None, :, :] + cd_block + span_block + mask_add[None, :, :]
    flat = totals.reshape(-1)
    idx = int(np.argmax(flat))
    val = int(flat[idx])
    per_x2 = m * m
    x2_local, rem = divmod(idx, per_x2)
    i1, i2 = divmod(rem, m)
    return val, x2_local, i1, i2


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
    mask_add = np.where(mask, 0, _MASK_PENALTY)

    G0 = _g0_matrix(Rx, Ry, a, b)
    Gopt = _table_value_matrix(table, Rx, Ry) if table is not None else None

    x_arr = np.array(x_interior, dtype=np.int64)
    nx = len(x_arr)
    ix_arr, ix_lc_arr = _col_index_arrays(Rx, Lc, x_arr)

    use_cd_cache = nx * m * m * 8 <= _CD_CACHE_BYTE_LIMIT
    cd0 = _cd_cache(G0, ix_arr, ix_lc_arr, iy_wc_y1, iy_wc_y2) if use_cd_cache else None
    cd_opt = (
        _cd_cache(Gopt, ix_arr, ix_lc_arr, iy_wc_y1, iy_wc_y2) if use_cd_cache and Gopt is not None else None
    )

    best_pin_total = 0
    best_pin_cells: tuple[int, int, int, int] | None = None
    best_opt_total = 0
    best_opt_cells: tuple[int, int, int, int] | None = None

    cells_evaluated = 0
    complete = True
    stopped = False

    # Two paths over the (x1, x2) enumeration, chosen once by `m`
    # (interior-y count): the *vectorized* path batches an entire x1's
    # remaining x2 range into one `(n_x2, m, m)` numpy block; the
    # *original per-pair* path (task 12's hoisted/cached loop, unchanged)
    # does one Python-level iteration per pair. Measured on this Mac,
    # across `nx` up to the raster-point cap: the vectorized path wins
    # decisively when `row_cells = m*(m-1)//2` is small enough that the
    # budget check essentially never trips (task F-A's documented gap —
    # elongated pallets, `m` down to 1); the per-pair path wins once `m`
    # is large enough that the per-chunk array work (four `(n_x2, m, m)`
    # arrays summed + one `argmax`) outweighs its own Python overhead —
    # which, empirically, is also almost exactly where the budget check
    # starts bounding the per-pair path's total work anyway, so it stays
    # fast there regardless.
    #
    # Threshold chosen by measurement; see `_M_VECTORIZE_THRESHOLD`.
    use_vectorized_pairs = m <= _M_VECTORIZE_THRESHOLD

    if use_vectorized_pairs:
        for x1_pos, x1 in enumerate(x_interior):
            if stopped:
                break

            ix_x1 = int(ix_arr[x1_pos])
            ix_lc_x1 = int(ix_lc_arr[x1_pos])
            ab0 = G0[ix_x1, iy_y2] + G0[ix_lc_x1, iy_y1]
            ab_opt = (Gopt[ix_x1, iy_y2] + Gopt[ix_lc_x1, iy_y1]) if Gopt is not None else None

            n_x2 = nx - (x1_pos + 1)
            if n_x2 <= 0:
                continue

            budget_limited = False
            if row_cells > 0:
                max_afford = (budget - cells_evaluated) // row_cells
                if max_afford <= 0:
                    complete = False
                    stopped = True
                    break
                if max_afford < n_x2:
                    n_x2 = max_afford
                    budget_limited = True
            elif budget < 0:
                complete = False
                stopped = True
                break

            x2_slice = slice(x1_pos + 1, x1_pos + 1 + n_x2)
            x2_vals = x_arr[x2_slice]
            ix_span = _floor_idx(Rx, x2_vals - x1)

            if cd0 is not None:
                cd_row0 = cd0[x2_slice]
                cd_row_opt = cd_opt[x2_slice] if cd_opt is not None else None
            else:
                cd_row0 = _cd_cache(G0, ix_arr[x2_slice], ix_lc_arr[x2_slice], iy_wc_y1, iy_wc_y2)
                cd_row_opt = (
                    _cd_cache(Gopt, ix_arr[x2_slice], ix_lc_arr[x2_slice], iy_wc_y1, iy_wc_y2)
                    if Gopt is not None
                    else None
                )

            # Chunk the x2 axis so each (chunk, m, m) block stays bounded in
            # memory; chunks are visited in ascending x2 order and only a
            # strictly greater total replaces the best, so the first maximum
            # in (x2, y1, y2) order wins exactly as in the per-pair loop.
            chunk = max(1, _CHUNK_ELEMS // (m * m))
            for c0 in range(0, n_x2, chunk):
                c1 = min(n_x2, c0 + chunk)
                span0 = G0[ix_span[c0:c1, None, None], iy_span[None, :, :]]
                val, x2_local, i1, i2 = _best_in_chunk(ab0, cd_row0[c0:c1], span0, mask_add, m)
                if val > best_pin_total:
                    best_pin_total = val
                    best_pin_cells = (x1, int(x2_vals[c0 + x2_local]), int(ys[i1]), int(ys[i2]))

                if Gopt is not None:
                    assert ab_opt is not None and cd_row_opt is not None
                    span_opt = Gopt[ix_span[c0:c1, None, None], iy_span[None, :, :]]
                    val_opt, x2_local_opt, j1, j2 = _best_in_chunk(
                        ab_opt, cd_row_opt[c0:c1], span_opt, mask_add, m
                    )
                    if val_opt > best_opt_total:
                        best_opt_total = val_opt
                        best_opt_cells = (x1, int(x2_vals[c0 + x2_local_opt]), int(ys[j1]), int(ys[j2]))

            cells_evaluated += n_x2 * row_cells

            if budget_limited:
                complete = False
                stopped = True
                break
    else:
        for x1_pos, x1 in enumerate(x_interior):
            if stopped:
                break

            ix_x1 = int(ix_arr[x1_pos])
            ix_lc_x1 = int(ix_lc_arr[x1_pos])
            ab0 = G0[ix_x1, iy_y2] + G0[ix_lc_x1, iy_y1]
            ab_opt = (Gopt[ix_x1, iy_y2] + Gopt[ix_lc_x1, iy_y1]) if Gopt is not None else None

            for x2_pos, x2 in enumerate(x_interior):
                if x2 <= x1:
                    continue
                if cells_evaluated + row_cells > budget:
                    complete = False
                    stopped = True
                    break

                if cd0 is not None:
                    cd_row0 = cd0[x2_pos]
                    cd_row_opt = cd_opt[x2_pos] if cd_opt is not None else None
                else:
                    ix_lc_x2 = int(ix_lc_arr[x2_pos])
                    ix_x2 = int(ix_arr[x2_pos])
                    cd_row0 = G0[ix_lc_x2, iy_wc_y1] + G0[ix_x2, iy_wc_y2]
                    cd_row_opt = (
                        (Gopt[ix_lc_x2, iy_wc_y1] + Gopt[ix_x2, iy_wc_y2]) if Gopt is not None else None
                    )

                ix_span = int(_floor_idx(Rx, x2 - x1))

                masked_pin = ab0 + cd_row0 + G0[ix_span, iy_span] + mask_add
                idx = int(np.argmax(masked_pin))
                val = int(masked_pin.flat[idx])
                if val > best_pin_total:
                    i1, i2 = divmod(idx, m)
                    best_pin_total = val
                    best_pin_cells = (x1, x2, int(ys[i1]), int(ys[i2]))

                if Gopt is not None:
                    assert ab_opt is not None and cd_row_opt is not None
                    masked_opt = ab_opt + cd_row_opt + Gopt[ix_span, iy_span] + mask_add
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
