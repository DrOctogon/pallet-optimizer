"""Independent ground-truth oracle fixture builder for the pallet-optimizer
solver's test suite.

This script is DELIBERATELY an independent formulation of the 2D packing
problem: a unit-cell coverage integer program (one BoolVar per
(orientation, i, j) placement, one <= 1 coverage constraint per unit grid
cell). It must NEVER import `palletopt_solver` and must NEVER use the
solver's raster-point reduction -- the whole point of this fixture is a
ground truth computed by a methodologically different model, so that a bug
shared between the solver and its own tests cannot hide.

Run with:
    env -u PYTHONPATH uv run python solver/tests/oracle/build_fixture.py

Writes solver/tests/fixtures/oracle_instances.json (sorted keys, indent 1).
"""

import json
import random
from pathlib import Path

from ortools.sat.python import cp_model

SEED = 20261021

PINNED_INSTANCES = [
    (42, 26, 9, 4, 30),
    (41, 41, 13, 7, 18),
    (45, 34, 12, 3, 41),
    (41, 31, 13, 3, 32),
    (13, 8, 4, 4, 6),
]

TARGET_RANDOM_INSTANCES = 60

FIXTURE_PATH = Path(__file__).parent.parent / "fixtures" / "oracle_instances.json"


def solve_unit_cell_model(L: int, W: int, a: int, b: int, time_limit_s: float):
    """Independent unit-cell coverage model.

    Grid is the integer lattice of unit cells [0, L) x [0, W). For each
    orientation of the a x b item (a x b, and b x a if a != b) and each
    valid top-left integer placement (i, j), a BoolVar represents "an item
    is placed here". Each unit cell may be covered by at most one placed
    item. Maximize the number of placements.

    Returns (status, best_count) where status is a cp_model status enum
    value and best_count is the objective value (may be a lower bound if
    status is not OPTIMAL).
    """
    model = cp_model.CpModel()

    orientations = {(a, b)}
    if a != b:
        orientations.add((b, a))

    placement_vars = []
    # cell_covers[(x, y)] -> list of BoolVars of placements covering that cell
    cell_covers: dict[tuple[int, int], list] = {}

    for w, h in orientations:
        if w > L or h > W:
            continue
        for i in range(L - w + 1):
            for j in range(W - h + 1):
                var = model.new_bool_var(f"p_{w}_{h}_{i}_{j}")
                placement_vars.append(var)
                for x in range(i, i + w):
                    for y in range(j, j + h):
                        cell_covers.setdefault((x, y), []).append(var)

    for covering_vars in cell_covers.values():
        model.add_at_most_one(covering_vars)

    model.maximize(sum(placement_vars))

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 8
    solver.parameters.max_time_in_seconds = time_limit_s
    status = solver.solve(model)

    best_count = int(solver.objective_value) if placement_vars else 0
    return status, best_count


def solve_optimal_or_none(L: int, W: int, a: int, b: int):
    """Try 8s, retry once at 32s. Return optimum count or None if it never
    reaches OPTIMAL."""
    status, count = solve_unit_cell_model(L, W, a, b, time_limit_s=8.0)
    if status == cp_model.OPTIMAL:
        return count
    status, count = solve_unit_cell_model(L, W, a, b, time_limit_s=32.0)
    if status == cp_model.OPTIMAL:
        return count
    return None


def draw_random_instance(rng: random.Random):
    """Draw one candidate (L, W, a, b) per the brief's rules. Returns None
    if the draw is skipped due to the area-ratio cap."""
    b = rng.randint(2, 9)
    a = rng.randint(b, 14)
    L = rng.randint(3 * a, 45)
    W = rng.randint(2 * a, L)
    if (L * W) // (a * b) > 80:
        return None
    return (L, W, a, b)


def main():
    rng = random.Random(SEED)

    instances = []
    seen_keys = set()

    discarded_non_optimal = 0
    discarded_skipped_ratio = 0
    retried_count = 0

    print(f"Building pinned instances ({len(PINNED_INSTANCES)})...")
    for L, W, a, b, expected_optimum in PINNED_INSTANCES:
        status, count = solve_unit_cell_model(L, W, a, b, time_limit_s=32.0)
        if status != cp_model.OPTIMAL:
            raise SystemExit(
                f"BLOCKED: pinned instance L={L} W={W} a={a} b={b} did not reach "
                f"OPTIMAL at 32s (status={solver_status_name(status)})"
            )
        if count != expected_optimum:
            raise SystemExit(
                f"BLOCKED: pinned instance L={L} W={W} a={a} b={b} CP-SAT optimum "
                f"{count} != expected {expected_optimum}"
            )
        instances.append({"L": L, "W": W, "a": a, "b": b, "optimum": count})
        seen_keys.add((L, W, a, b))
        print(f"  pinned ({L},{W},{a},{b}) -> optimum {count} OK")

    print(f"Drawing random instances until {TARGET_RANDOM_INSTANCES} accepted...")
    accepted = 0
    attempt = 0
    while accepted < TARGET_RANDOM_INSTANCES:
        attempt += 1
        draw = draw_random_instance(rng)
        if draw is None:
            discarded_skipped_ratio += 1
            continue
        L, W, a, b = draw
        if (L, W, a, b) in seen_keys:
            continue

        status, count = solve_unit_cell_model(L, W, a, b, time_limit_s=8.0)
        if status != cp_model.OPTIMAL:
            retried_count += 1
            status, count = solve_unit_cell_model(L, W, a, b, time_limit_s=32.0)
        if status != cp_model.OPTIMAL:
            discarded_non_optimal += 1
            print(f"  attempt {attempt}: ({L},{W},{a},{b}) discarded (non-OPTIMAL)")
            continue

        instances.append({"L": L, "W": W, "a": a, "b": b, "optimum": count})
        seen_keys.add((L, W, a, b))
        accepted += 1
        print(
            f"  attempt {attempt}: ({L},{W},{a},{b}) -> optimum {count} "
            f"[{accepted}/{TARGET_RANDOM_INSTANCES}]"
        )

    data = {
        "generator": "unit-cell CP-SAT",
        "seed": SEED,
        "instances": instances,
    }

    FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with FIXTURE_PATH.open("w") as f:
        json.dump(data, f, sort_keys=True, indent=1)
        f.write("\n")

    print("\nDone.")
    print(f"Total instances written: {len(instances)}")
    print(f"Random draws attempted: {attempt}")
    print(f"Discarded (area-ratio skip): {discarded_skipped_ratio}")
    print(f"Discarded (non-OPTIMAL after retry): {discarded_non_optimal}")
    print(f"Retried at 32s: {retried_count}")
    print(f"Wrote: {FIXTURE_PATH}")


def solver_status_name(status):
    return cp_model.CpSolverStatus.Name(status)


if __name__ == "__main__":
    main()
