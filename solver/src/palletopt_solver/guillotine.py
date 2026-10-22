"""Exact guillotine DP over raster points, with reconstruction (spec §5.2
family 4). All lengths are integer units (micrometres); all public methods
accept and return Python ints (numpy scalars are cast at the boundary).

G[i, j] is the max item count achievable in a `Rx[i] x Ry[j]` rectangle
using only guillotine cuts (straight cuts corner-to-corner) whose pieces
are each filled homogeneously or recursively guillotine-cut. `kind[i, j]`
records how the optimum at that cell was achieved (0 = homogeneous fill,
1 = vertical cut, 2 = horizontal cut) and `pos[i, j]` records the raster
index of the cut (meaningless when `kind == 0`). Ties are broken in that
same order: homogeneous, then vertical, then horizontal, with the
first-found (ascending raster index) maximum winning within each kind.
"""

import numpy as np

from palletopt_solver.geometry import Rect, homogeneous_rects
from palletopt_solver.raster import floor_index, raster_points

KIND_HOMOGENEOUS = 0
KIND_VERTICAL = 1
KIND_HORIZONTAL = 2


class GuillotineTable:
    def __init__(
        self,
        Lc: int,
        Wc: int,
        a: int,
        b: int,
        Rx: np.ndarray,
        Ry: np.ndarray,
        G: np.ndarray,
        kind: np.ndarray,
        pos: np.ndarray,
    ) -> None:
        self.Lc = Lc
        self.Wc = Wc
        self.a = a
        self.b = b
        self.Rx = Rx
        self.Ry = Ry
        self.G = G
        self.kind = kind
        self.pos = pos

    @classmethod
    def build(cls, Lc: int, Wc: int, a: int, b: int) -> "GuillotineTable":
        Rx = raster_points(Lc, a, b)
        Ry = raster_points(Wc, a, b)
        nx, ny = len(Rx), len(Ry)

        X = Rx[:, None]
        Y = Ry[None, :]
        G = np.maximum((X // a) * (Y // b), (X // b) * (Y // a)).astype(np.int32)
        kind = np.zeros((nx, ny), dtype=np.int8)
        pos = np.zeros((nx, ny), dtype=np.int32)

        for i in range(1, nx):
            x = int(Rx[i])

            # Vertical cuts: vectorized over all j, per spec/ruling (e).
            ks = [k for k in range(1, i) if Rx[k] <= x / 2]
            if ks:
                ks_arr = np.array(ks, dtype=np.int64)
                ms_arr = np.array([floor_index(Rx, x - int(Rx[k])) for k in ks], dtype=np.int64)
                cand = G[ks_arr, :] + G[ms_arr, :]  # shape (len(ks), ny)
                best_idx = cand.argmax(axis=0)  # first max wins, per column
                best_val = cand[best_idx, np.arange(ny)]
                mask = best_val > G[i, :]
                G[i, mask] = best_val[mask]
                kind[i, mask] = KIND_VERTICAL
                pos[i, mask] = ks_arr[best_idx[mask]]

            # Horizontal cuts: within row i, j ascending (plain loop, as
            # in the spike); only considered after vertical cuts so ties
            # resolve homogeneous < vertical < horizontal.
            row = G[i, :]
            krow = kind[i, :]
            prow = pos[i, :]
            for j in range(1, ny):
                y = int(Ry[j])
                cs = [c for c in range(1, j) if Ry[c] <= y / 2]
                if not cs:
                    continue
                cs_arr = np.array(cs, dtype=np.int64)
                ds_arr = np.array([floor_index(Ry, y - int(Ry[c])) for c in cs], dtype=np.int64)
                cand = row[cs_arr] + row[ds_arr]
                best_idx = int(np.argmax(cand))
                best_val = int(cand[best_idx])
                if best_val > row[j]:
                    row[j] = best_val
                    krow[j] = KIND_HORIZONTAL
                    prow[j] = cs_arr[best_idx]

        return cls(int(Lc), int(Wc), int(a), int(b), Rx, Ry, G, kind, pos)

    def value(self, x: int, y: int) -> int:
        """Floor-to-raster lookup: 0 if `x` or `y` is negative or below the
        smallest positive raster point; otherwise
        `G[floor_index(Rx, x), floor_index(Ry, y)]`."""
        if x < 0 or y < 0:
            return 0
        if len(self.Rx) > 1 and x < int(self.Rx[1]):
            return 0
        if len(self.Ry) > 1 and y < int(self.Ry[1]):
            return 0
        i = floor_index(self.Rx, x)
        j = floor_index(self.Ry, y)
        return int(self.G[i, j])

    def best(self) -> int:
        return self.value(self.Lc, self.Wc)

    def rects(self, x: int, y: int, ox: int = 0, oy: int = 0) -> list[Rect]:
        """Reconstruct a layout achieving `value(x, y)`, placed at
        `(ox, oy)`. Iterative (explicit stack), no recursion."""
        i0 = floor_index(self.Rx, x)
        j0 = floor_index(self.Ry, y)
        result: list[Rect] = []
        stack: list[tuple[int, int, int, int]] = [(i0, j0, int(ox), int(oy))]
        while stack:
            i, j, cx, cy = stack.pop()
            k = int(self.kind[i, j])
            if k == KIND_HOMOGENEOUS:
                result.extend(homogeneous_rects(int(self.Rx[i]), int(self.Ry[j]), self.a, self.b, cx, cy))
            elif k == KIND_VERTICAL:
                kk = int(self.pos[i, j])
                left_width = int(self.Rx[kk])
                right_width = int(self.Rx[i]) - left_width
                mi = floor_index(self.Rx, right_width)
                stack.append((kk, j, cx, cy))
                stack.append((mi, j, cx + left_width, cy))
            else:  # KIND_HORIZONTAL
                cc = int(self.pos[i, j])
                bottom_height = int(self.Ry[cc])
                top_height = int(self.Ry[j]) - bottom_height
                dj = floor_index(self.Ry, top_height)
                stack.append((i, cc, cx, cy))
                stack.append((i, dj, cx, cy + bottom_height))
        return result
