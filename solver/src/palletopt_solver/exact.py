"""Deterministic CP-SAT exact layer phase (spec §5.3, family "optimized",
amended 2026-10-21 to the raster-cell coverage model).

Raster-cell coverage model: a candidate is any (x, y, dx, dy) with x in Rx,
y in Ry, x + dx <= Lc, y + dy <= Wc, for both orientations (a, b) and
(b, a) (one orientation only when a == b, per ruling (b)). Each candidate
gets one BoolVar. For every raster grid cell `[Rx[i], Rx[i+1]) x
[Ry[j], Ry[j+1])`, collect the candidates covering it (a placement
(x, y, w, h) covers cell (i, j) for i in [index(x), index(x+w)) and j in
[index(y), index(y+h)), where index(v) is v's position in Rx/Ry — x + w
and y + h are themselves raster points because R is closed under adding a
or b) and add `add_at_most_one` over cells with >= 2 covering candidates
(two raster-cornered rectangles overlap iff they share a raster cell).
The objective count is capped at `ub`, and the solver maximizes the
placed count.

This replaces the earlier `AddNoOverlap2D` formulation: single-worker
CP-SAT (required for determinism) could not reliably prove optimality on
the 42x26/9x4 case within the deterministic-time budget under
`AddNoOverlap2D` (stuck at FEASIBLE 29), even with `optimize_with_core` or
multiple interleaved workers. The raster-cell coverage model is a pure
packing ILP (no scheduling constraint propagation) and resolves this.

Determinism (ruling (a)): `num_workers = 1`, `random_seed = 0`,
`linearization_level = 2`, and `max_deterministic_time` (not
`max_time_in_seconds`, which is wall-clock and would break determinism)
bound the search. Candidate counting happens before the model is built
(ruling (c)): if it exceeds `max_candidates` the function returns
`SKIPPED_TOO_LARGE` immediately without touching CP-SAT.

All lengths are integer units (micrometres); all public functions accept
and return Python ints. The solver is a pure library: no I/O, no global
mutable state, and (aside from the deterministic-time budget, which only
bounds search effort, not the result) no wall-clock-dependent results.
"""

import bisect
from dataclasses import dataclass
from typing import Literal

import numpy as np
from ortools.sat.python import cp_model

from palletopt_solver.geometry import Layout, Rect

Status = Literal["OPTIMAL", "FEASIBLE", "SKIPPED_TOO_LARGE", "UNKNOWN"]


@dataclass(frozen=True)
class ExactResult:
    status: Status
    count: int
    layout: Layout | None


def _orientations(a: int, b: int) -> tuple[tuple[int, int], ...]:
    return ((a, b),) if a == b else ((a, b), (b, a))


def _candidates(
    Lc: int, Wc: int, a: int, b: int, Rx: np.ndarray, Ry: np.ndarray
) -> list[tuple[int, int, int, int]]:
    """All (x, y, dx, dy) candidates across both orientations, in a fixed
    (orientation, x ascending, y ascending) order so model construction
    (and therefore `AddHint` application) is deterministic."""
    out: list[tuple[int, int, int, int]] = []
    for dx, dy in _orientations(a, b):
        for x in Rx:
            xi = int(x)
            if xi + dx > Lc:
                continue
            for y in Ry:
                yi = int(y)
                if yi + dy > Wc:
                    continue
                out.append((xi, yi, dx, dy))
    return out


def exact_layer(
    Lc: int,
    Wc: int,
    a: int,
    b: int,
    Rx: np.ndarray,
    Ry: np.ndarray,
    ub: int,
    hint: Layout | None,
    max_candidates: int = 2500,
    deterministic_time: float = 2.0,
) -> ExactResult:
    candidates = _candidates(Lc, Wc, a, b, Rx, Ry)
    if len(candidates) > max_candidates:
        return ExactResult("SKIPPED_TOO_LARGE", 0, None)

    hint_rects: set[Rect] = set(hint.rects) if hint is not None else set()

    Rx_list = [int(v) for v in Rx]
    Ry_list = [int(v) for v in Ry]

    model = cp_model.CpModel()
    lits: list[cp_model.IntVar] = [model.new_bool_var("") for _ in candidates]

    # Raster grid cell -> list of covering candidate literals. Cell (i, j)
    # spans [Rx[i], Rx[i+1]) x [Ry[j], Ry[j+1]); a placement (x, y, w, h)
    # covers i in [index(x), index(x+w)) and j in [index(y), index(y+h)).
    # x + w and y + h are themselves raster points (R is closed under
    # adding a or b), which `bisect_left` below relies on.
    cover: dict[tuple[int, int], list[cp_model.IntVar]] = {}
    for lit, (x, y, dx, dy) in zip(lits, candidates, strict=True):
        i0 = bisect.bisect_left(Rx_list, x)
        i1 = bisect.bisect_left(Rx_list, x + dx)
        j0 = bisect.bisect_left(Ry_list, y)
        j1 = bisect.bisect_left(Ry_list, y + dy)
        # x + dx and y + dy are themselves raster points (R is closed
        # under adding a or b), so the right/top edge lands exactly on a
        # grid line rather than splitting a cell.
        assert i1 < len(Rx_list) and Rx_list[i1] == x + dx
        assert j1 < len(Ry_list) and Ry_list[j1] == y + dy
        for i in range(i0, i1):
            for j in range(j0, j1):
                cover.setdefault((i, j), []).append(lit)

    for lits_in_cell in cover.values():
        if len(lits_in_cell) > 1:
            model.add_at_most_one(lits_in_cell)

    model.add(sum(lits) <= ub)
    model.maximize(sum(lits))

    if hint_rects:
        for lit, (x, y, dx, dy) in zip(lits, candidates, strict=True):
            if (x, y, dx, dy) in hint_rects:
                model.add_hint(lit, 1)

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 0
    solver.parameters.linearization_level = 2
    solver.parameters.max_deterministic_time = deterministic_time
    status = solver.solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return ExactResult("UNKNOWN", 0, None)

    status_name: Status = "OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE"
    rects = tuple(
        sorted(
            (x, y, dx, dy)
            for lit, (x, y, dx, dy) in zip(lits, candidates, strict=True)
            if solver.value(lit)
        )
    )
    return ExactResult(status_name, len(rects), Layout("optimized", rects))
