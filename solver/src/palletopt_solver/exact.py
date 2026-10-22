"""Deterministic CP-SAT exact layer phase (spec §5.3, family "optimized").

Raster-placement model: a candidate is any (x, y, dx, dy) with x in Rx, y
in Ry, x + dx <= Lc, y + dy <= Wc, for both orientations (a, b) and (b, a)
(one orientation only when a == b, per ruling (b)). Each candidate gets one
BoolVar and a pair of optional fixed-size interval vars; `AddNoOverlap2D`
forbids overlapping placements, the objective count is capped at `ub`, and
the solver maximizes the placed count.

Determinism (ruling (a)): `num_workers = 1`, `random_seed = 0`, and
`max_deterministic_time` (not `max_time_in_seconds`, which is wall-clock
and would break determinism) bound the search. Candidate counting happens
before the model is built (ruling (c)): if it exceeds `max_candidates` the
function returns `SKIPPED_TOO_LARGE` immediately without touching CP-SAT.

All lengths are integer units (micrometres); all public functions accept
and return Python ints. The solver is a pure library: no I/O, no global
mutable state, and (aside from the deterministic-time budget, which only
bounds search effort, not the result) no wall-clock-dependent results.
"""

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

    model = cp_model.CpModel()
    lits: list[cp_model.IntVar] = []
    x_intervals = []
    y_intervals = []
    for x, y, dx, dy in candidates:
        lit = model.new_bool_var("")
        lits.append(lit)
        x_intervals.append(model.new_optional_fixed_size_interval_var(x, dx, lit, ""))
        y_intervals.append(model.new_optional_fixed_size_interval_var(y, dy, lit, ""))

    model.add_no_overlap_2d(x_intervals, y_intervals)
    model.add(sum(lits) <= ub)
    model.maximize(sum(lits))

    if hint_rects:
        for lit, (x, y, dx, dy) in zip(lits, candidates, strict=True):
            model.add_hint(lit, 1 if (x, y, dx, dy) in hint_rects else 0)

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 0
    solver.parameters.max_deterministic_time = deterministic_time
    # Single-worker CP-SAT loses the multi-strategy portfolio search that
    # normally proves optimality on this raster-packing model quickly;
    # core-based (MaxSAT-style) optimization recovers that within one
    # thread and is still fully deterministic (same seed, same worker
    # count).
    solver.parameters.optimize_with_core = True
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
