# THROWAWAY SPIKE: feasibility/timing of guillotine DP + five-block search on raster points.
import bisect, time, sys
import numpy as np

def raster(D, a, b):
    pts = set()
    r = 0
    while r * a <= D:
        s = 0
        while r * a + s * b <= D:
            pts.add(r * a + s * b); s += 1
        r += 1
    return sorted(pts)

def solve(L, W, l, w):
    t0 = time.perf_counter()
    Rx, Ry = raster(L, l, w), raster(W, l, w)
    nx, ny = len(Rx), len(Ry)
    ix = lambda v: bisect.bisect_right(Rx, v) - 1
    iy = lambda v: bisect.bisect_right(Ry, v) - 1
    X = np.array(Rx)[:, None]; Y = np.array(Ry)[None, :]
    G = np.maximum((X // l) * (Y // w), (X // w) * (Y // l)).astype(np.int32)
    for i in range(1, nx):
        x = Rx[i]
        ks = [k for k in range(1, i) if Rx[k] <= x / 2]
        if ks:
            ms = [ix(x - Rx[k]) for k in ks]
            G[i, :] = np.maximum(G[i, :], (G[ks, :] + G[ms, :]).max(axis=0))
        row = G[i]
        for j in range(1, ny):
            y = Ry[j]
            cs = [c for c in range(1, j) if Ry[c] <= y / 2]
            if cs:
                ds = [iy(y - Ry[c]) for c in cs]
                row[j] = max(row[j], int((row[cs] + row[ds]).max()))
    t_g = time.perf_counter() - t0
    best_g = int(G[nx - 1, ny - 1])
    # five-block, top level, blocks valued by G
    ixv = np.array([ix(v) for v in range(L + 1)]); iyv = np.array([iy(v) for v in range(W + 1)])
    xs = [x for x in Rx if 0 < x < L]; ys = np.array([y for y in Ry if 0 < y < W])
    best5 = 0
    Y1, Y2 = np.meshgrid(ys, ys, indexing="ij"); mask = Y1 < Y2
    for a, x1 in enumerate(xs):
        for x2 in xs[a + 1:]:
            v = (G[ixv[x1]][iyv[Y2]] + G[ixv[L - x1]][iyv[Y1]] + G[ixv[L - x2]][iyv[W - Y1]]
                 + G[ixv[x2]][iyv[W - Y2]] + G[ixv[x2 - x1]][iyv[np.where(mask, Y2 - Y1, 0)]])
            m = int(v[mask].max()) if mask.any() else 0
            best5 = max(best5, m)
    t = time.perf_counter() - t0
    ub = (Rx[-1] * Ry[-1]) // (l * w)
    return dict(n=(nx, ny), guill=best_g, five=best5, ub=ub, t_guill=round(t_g, 3), t_total=round(t, 3))

cases = [  # (L, W, l, w) in mm
    (1219, 1016, 406, 305), (1219, 1016, 300, 200), (1200, 800, 400, 300), (1200, 1000, 250, 160),
    (1219, 1016, 152, 102), (1200, 800, 120, 80), (1219, 1016, 101, 76), (1219, 1016, 61, 41),
    (43, 26, 7, 3), (40, 25, 7, 3), (52, 33, 9, 4),
]
if __name__ == "__main__":
    for c in cases:
        print(c, solve(*c)); sys.stdout.flush()
