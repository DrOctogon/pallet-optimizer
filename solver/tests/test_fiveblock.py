import time

import numpy as np
import palletopt_solver.fiveblock as fb
import pytest
from palletopt_solver.fiveblock import five_block
from palletopt_solver.geometry import assert_valid_layout
from palletopt_solver.guillotine import GuillotineTable
from palletopt_solver.raster import raster_points


def run(L, W, a, b, budget=10**12, with_table=True):
    Rx, Ry = raster_points(L, a, b), raster_points(W, a, b)
    return five_block(L, W, a, b, Rx, Ry, GuillotineTable.build(L, W, a, b) if with_table else None, budget)


def test_classic_pinwheel():
    r = run(3, 3, 2, 1)
    assert r.pinwheel.count == 4 and r.complete  # 4 around an empty centre; column gets 3


@pytest.mark.parametrize(
    "L,W,a,b,v",
    [
        (41, 41, 13, 7, 18),
        (45, 34, 12, 3, 41),
        (41, 31, 13, 3, 32),
        (42, 26, 9, 4, 29),
    ],
)
def test_optimized_counts(L, W, a, b, v):
    r = run(L, W, a, b)
    assert r.optimized.count == v
    assert_valid_layout(r.optimized.rects, L, W)


def test_square_footprint_too_few_points():
    r = run(13, 8, 4, 4)
    assert r.pinwheel is None and r.optimized is None and r.complete and r.cells_evaluated == 0


def test_budget_stops():
    r = run(1219, 1016, 61, 41, budget=1000)
    assert r.complete is False and r.cells_evaluated <= 1000


def test_no_table_no_optimized():
    assert run(41, 41, 13, 7, with_table=False).optimized is None


def test_layouts_valid():
    r = run(48, 40, 16, 12)
    assert_valid_layout(r.pinwheel.rects, 48, 40)


def test_no_regression_vs_guillotine():
    """Five-block on the 1219x1016/101x76 instance (guillotine alone
    scores 160, spec §5.5 table) must finish fast and never score below
    guillotine's own optimum."""
    t0 = time.perf_counter()
    r = run(1219, 1016, 101, 76)
    elapsed = time.perf_counter() - t0
    assert elapsed < 3.0
    assert r.optimized is None or r.optimized.count >= 160


def _fb_key(r):
    def lay(layout):
        return None if layout is None else (layout.family, tuple(layout.rects))

    return (lay(r.pinwheel), lay(r.optimized), r.cells_evaluated, r.complete)


@pytest.mark.parametrize("m", [17, 18, 19, 35, 36, 37])
@pytest.mark.parametrize("budget", [10**12, 5000, 0])
@pytest.mark.parametrize("with_table", [True, False])
def test_pair_paths_identical_around_threshold(monkeypatch, m, budget, with_table):
    """The vectorized (chunked) and per-pair loops must agree exactly - same
    layouts, budget accounting and tie-break - on both sides of the
    `_M_VECTORIZE_THRESHOLD` cutover, including budget-stopped runs."""
    nx = 120
    Rx = np.arange(0, nx + 2, dtype=np.int64)
    Ry = np.arange(0, m + 2, dtype=np.int64)
    Lc, Wc = int(Rx[-1]), int(Ry[-1])
    table = GuillotineTable.build(Lc, Wc, 1, 1) if with_table else None
    monkeypatch.setattr(fb, "_M_VECTORIZE_THRESHOLD", 10**9)
    vec = fb.five_block(Lc, Wc, 1, 1, Rx, Ry, table, budget)
    monkeypatch.setattr(fb, "_M_VECTORIZE_THRESHOLD", -1)
    pair = fb.five_block(Lc, Wc, 1, 1, Rx, Ry, table, budget)
    assert _fb_key(vec) == _fb_key(pair)


def test_vectorized_chunking_matches_unchunked(monkeypatch):
    """Forcing tiny x2 chunks must not change the result (first-maximum order
    across chunk boundaries)."""
    Rx = np.arange(0, 82, dtype=np.int64)
    Ry = np.arange(0, 14, dtype=np.int64)
    table = GuillotineTable.build(81, 13, 1, 1)
    monkeypatch.setattr(fb, "_M_VECTORIZE_THRESHOLD", 10**9)
    whole = fb.five_block(81, 13, 1, 1, Rx, Ry, table, 10**12)
    monkeypatch.setattr(fb, "_CHUNK_ELEMS", 12 * 12 * 3)  # 3 x2 values per chunk
    chunked = fb.five_block(81, 13, 1, 1, Rx, Ry, table, 10**12)
    assert _fb_key(whole) == _fb_key(chunked)


@pytest.mark.parametrize(
    "L,W,a,b",
    [(1417, 393, 31, 31), (2093, 314, 119, 70), (620, 140, 47, 13), (42, 26, 9, 4)],
)
@pytest.mark.parametrize("budget", [10**12, 20_000])
def test_chunk_offsets_with_real_rasters(monkeypatch, L, W, a, b, budget):
    """Non-unit rasters with tiny chunks (1-2 x2 values per chunk) so the winning
    (x2, y1, y2) usually lies beyond the first chunk: the vectorized path must
    still equal the per-pair path (guards the `c0 +` offsets and per-chunk slices)."""
    Rx, Ry = raster_points(L, a, b), raster_points(W, a, b)
    table = GuillotineTable.build(L, W, a, b)
    m = int(((Ry > 0) & (Ry < W)).sum())
    monkeypatch.setattr(fb, "_M_VECTORIZE_THRESHOLD", -1)
    pair = fb.five_block(L, W, a, b, Rx, Ry, table, budget)
    monkeypatch.setattr(fb, "_M_VECTORIZE_THRESHOLD", 10**9)
    monkeypatch.setattr(fb, "_CHUNK_ELEMS", max(1, m * m))
    vec = fb.five_block(L, W, a, b, Rx, Ry, table, budget)
    assert _fb_key(vec) == _fb_key(pair)
