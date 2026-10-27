"""`load_vehicle`: floor packing with door, height and payload checks
(spec §6.4; task T2). Depends only on slice 1's `solve`/`Inputs`/
`check_problem_size` and this package's T1 `door_orientations`/
`footprint_key` -- never on `casedesign` or `innerdesign` (package
docstring, `vehicle/__init__.py`).
"""

from __future__ import annotations

import json
import time
from concurrent.futures import Executor
from concurrent.futures.process import BrokenProcessPool
from typing import Any

from palletopt_solver import (
    SOLVER_VERSION,
    AxisPair,
    Case,
    Constraints,
    Inputs,
    OptAxisPair,
    Pallet,
    check_problem_size,
    q,
    qw,
)
from palletopt_solver import (
    mm as to_mm,
)
from palletopt_solver.pipeline import solve
from palletopt_solver.units import qw_floor
from palletopt_solver.vehicle.limits import distinct_footprints, door_orientations, footprint_key
from palletopt_solver.vehicle.models import (
    Layout,
    LoadResult,
    Placement,
    UnitLoad,
    Vehicle,
    VehicleLoadInputs,
    VehicleLoadMeta,
    VehicleLoadResult,
)

# §6.5: the shared pool is used only when there are more than this many
# distinct both-orientation footprints needing a real floor solve
# (mirrors casedesign/sweep.py's `_POOL_MIN_JOBS`).
_POOL_MIN_FOOTPRINTS = 8

# §6.4 step 3: the floor problem is a `single_sku_case` request with the
# pallet standing in for the vehicle floor, pallet height 1mm/weight 0,
# one layer, and the gross-weight limit turned off (payload is step 4,
# not this solve). The case weight is irrelevant to the floor placements
# themselves (only `max_layers=1` + an always-satisfied height budget
# matter), so any fixed positive value works.
_FLOOR_PALLET_HEIGHT_MM = 1.0
_FLOOR_CASE_WEIGHT_KG = 1.0
_FLOOR_MAX_GROSS_KG = 1e9


def _floor_inputs(
    floor_length_mm: float, floor_width_mm: float, a_mm: float, b_mm: float, height_mm: float
) -> Inputs:
    """Build the padded `single_sku_case` floor-packing request (spec
    §6.4 step 3) via `model_construct` so `Inputs`'s own aggregate
    validator -- which would call `check_problem_size` itself and raise
    before this module can classify a `FOOTPRINT_TOO_FINE` failure --
    never runs. Mirrors the controller's `spike/vehicle_limits.py`
    `build()` construction exactly.
    """
    case = Case(
        length_mm=a_mm,
        width_mm=b_mm,
        height_mm=height_mm,
        weight_kg=_FLOOR_CASE_WEIGHT_KG,
        allowed_upright=["H"],
    )
    pallet = Pallet(
        name="floor",
        length_mm=floor_length_mm,
        width_mm=floor_width_mm,
        height_mm=_FLOOR_PALLET_HEIGHT_MM,
        weight_kg=0.0,
    )
    constraints = Constraints(
        max_load_height_mm=_FLOOR_PALLET_HEIGHT_MM + height_mm,
        max_gross_weight_kg=_FLOOR_MAX_GROSS_KG,
        max_overhang_mm=AxisPair(length=0, width=0),
        max_underhang_mm=OptAxisPair(length=None, width=None),
        max_layers=1,
    )
    return Inputs.model_construct(
        schema_version=1, mode="single_sku_case", case=case, pallet=pallet, constraints=constraints
    )


def _passes_problem_size(
    floor_length_mm: float, floor_width_mm: float, a_mm: float, b_mm: float, height_mm: float
) -> bool:
    """§6.4 step 3's size check, run before any solve (grid or `solve()`)."""
    inputs = _floor_inputs(floor_length_mm, floor_width_mm, a_mm, b_mm, height_mm)
    return not check_problem_size(inputs)


def floor_job(inputs_json: str) -> str:
    """Top-level, picklable worker for one distinct both-orientation
    footprint's floor solve, exact phase on (spec §6.4 step 3, C8). The
    API/pool uses this directly (Phase 2's `solve_job` pattern,
    `casedesign/sweep.py`): JSON in, JSON out, so it crosses a process
    boundary with only picklable builtins.
    """
    job = json.loads(inputs_json)
    inputs = _floor_inputs(
        job["floor_length_mm"], job["floor_width_mm"], job["a_mm"], job["b_mm"], job["height_mm"]
    )
    result = solve(inputs, exact_phase=True)
    if not result.solutions:
        return json.dumps({"floor_count": 0, "proven_optimal": True, "family": None, "placements": []})
    sol = result.solutions[0]
    return json.dumps(
        {
            "floor_count": sol.cases_per_pallet,
            "proven_optimal": sol.proven_optimal,
            "family": sol.family,
            "placements": [
                {"x_mm": p.x_mm, "y_mm": p.y_mm, "dx_mm": p.dx_mm, "dy_mm": p.dy_mm} for p in sol.layer_a
            ],
        }
    )


def _grid_floor(
    nx_um: int, ny_um_count: int, a_um: int, b_um: int, gap_um: int, floor_width_um: int
) -> list[tuple[int, int, int, int]]:
    """§6.4 step 3's single-orientation closed-form grid, already in
    final floor coordinates: x from 0 (touching the front wall), y
    centred across the floor's true width."""
    total_width_used_um = ny_um_count * b_um + (ny_um_count - 1) * gap_um if ny_um_count > 0 else 0
    offset_y_um = (floor_width_um - total_width_used_um) // 2
    return [
        (i * (a_um + gap_um), offset_y_um + j * (b_um + gap_um), a_um, b_um)
        for i in range(nx_um)
        for j in range(ny_um_count)
    ]


def _true_placements_from_solve(
    raw: list[dict[str, float]], gap_um: int, floor_width_um: int
) -> list[tuple[int, int, int, int]]:
    """Un-pad `solve()`'s padded-pallet-centred placements to true floor
    coordinates (spec §6.4 step 3): shrink each padded rect by `gap_um`
    on both axes keeping its corner fixed (so neighbours end up exactly
    `gap_um` apart), then recompute the group's own bounding box and
    translate it so it touches the front wall (x=0) and is centred
    across the floor's true width (C5) -- independent of how `solve()`
    centred the padded group on the padded floor.
    """
    if not raw:
        return []
    shrunk = [(q(p["x_mm"]), q(p["y_mm"]), q(p["dx_mm"]) - gap_um, q(p["dy_mm"]) - gap_um) for p in raw]
    xmin = min(x for x, _, _, _ in shrunk)
    ymin = min(y for _, y, _, _ in shrunk)
    ymax = max(y + dy for _, y, _, dy in shrunk)
    offset_x = -xmin
    offset_y = (floor_width_um - (ymax - ymin)) // 2 - ymin
    return [(x + offset_x, y + offset_y, dx, dy) for x, y, dx, dy in shrunk]


class _FootprintGroup:
    __slots__ = ("label", "length_um", "width_um", "height_mm")

    def __init__(self, label: str, length_um: int, width_um: int, height_mm: float) -> None:
        self.label = label
        self.length_um = length_um
        self.width_um = width_um
        self.height_mm = height_mm


def load_vehicle(inputs: VehicleLoadInputs, *, executor: Executor | None = None) -> VehicleLoadResult:
    """Public entry point (spec §6.4): per-load door/height checks, one
    floor solve per distinct footprint (§6.2's sharing rule), payload
    trimming, and the §6.2 result/layout assembly."""
    t0 = time.perf_counter()
    vehicle = inputs.vehicle
    gap_mm = inputs.gap_mm
    gap_um = q(gap_mm)
    inside_length_um = q(vehicle.inside_mm.length)
    inside_width_um = q(vehicle.inside_mm.width)
    inside_height_um = q(vehicle.inside_mm.height)
    door_height_um = q(vehicle.door_mm.height)
    max_payload_mg = qw_floor(vehicle.max_payload_kg)

    early: dict[str, LoadResult] = {}
    groups: dict[str, _FootprintGroup] = {}

    for load in inputs.loads:
        height_um = q(load.height_mm)
        if height_um > inside_height_um:
            early[load.key] = _zero_result(load, "TOO_TALL", "height")
            continue
        if height_um > door_height_um:
            early[load.key] = _zero_result(load, "DOOR_TOO_LOW", "door")
            continue

        orientations = door_orientations(load, vehicle, inputs.allow_rotation)
        if not orientations:
            early[load.key] = _zero_result(load, "DOOR_TOO_NARROW", "door")
            continue

        key = footprint_key(load, vehicle, gap_mm, inputs.allow_rotation)
        assert key is not None  # orientations is non-empty, so a label exists
        label = "both" if len(orientations) == 2 else orientations[0]
        groups.setdefault(key, _FootprintGroup(label, q(load.length_mm), q(load.width_mm), load.height_mm))

    floor_results = _solve_floors(groups, inside_length_um, inside_width_um, gap_um, executor=executor)

    loads_by_key = {load.key: load for load in inputs.loads}
    results: list[LoadResult] = []
    layouts: dict[str, Layout] = {}

    for key, load in loads_by_key.items():
        if key in early:
            results.append(early[key])
            continue
        fkey = footprint_key(load, vehicle, gap_mm, inputs.allow_rotation)
        assert fkey is not None
        floor_count, proven_optimal, family, placements_um, orientations_label, size_reason = floor_results[
            fkey
        ]
        if size_reason is not None:
            result = _zero_result(load, size_reason, None)
            result = result.model_copy(update={"orientations": orientations_label})
            results.append(result)
            continue
        results.append(
            _finalize_result(
                load=load,
                vehicle=vehicle,
                gap_um=gap_um,
                floor_count=floor_count,
                proven_optimal=proven_optimal,
                family=family,
                placements_um=placements_um,
                orientations_label=orientations_label,
                max_payload_mg=max_payload_mg,
                fkey=fkey,
                layouts=layouts,
                inside_length_um=inside_length_um,
                inside_width_um=inside_width_um,
                inside_height_um=inside_height_um,
            )
        )

    pool_degraded = getattr(floor_results, "pool_degraded", False)
    timings_ms = {"total": round((time.perf_counter() - t0) * 1000, 3)}
    meta = VehicleLoadMeta(
        # R6: the same definition as the §6.5 cap (vehicle.limits.distinct_footprints),
        # not `len(groups)` -- a height-failing load's footprint must not count here
        # either, even when it isn't shared with any surviving load's footprint.
        distinct_footprints=distinct_footprints(inputs),
        pool_degraded=pool_degraded,
        timings_ms=timings_ms,
    )
    return VehicleLoadResult(
        schema_version=1, solver_version=SOLVER_VERSION, loads=results, layouts=layouts, meta=meta
    )


def _zero_result(load: UnitLoad, reason: str, limiting: str | None) -> LoadResult:
    return LoadResult(
        key=load.key,
        count=0,
        floor_count=0,
        payload_count=0,
        units_per_vehicle=0,
        limiting=limiting,
        reason=reason,
        turned_count=0,
        orientations=None,
        payload_used_kg=0.0,
        payload_used_frac=0.0,
        floor_used_frac=0.0,
        cube_used_frac=0.0,
        layout_key=None,
    )


class _FloorResults(dict):
    pool_degraded: bool = False


def _solve_floors(
    groups: dict[str, _FootprintGroup],
    inside_length_um: int,
    inside_width_um: int,
    gap_um: int,
    *,
    executor: Executor | None,
) -> _FloorResults:
    """One floor computation per distinct footprint group: §6.4 step 3's
    size check first, then either the closed-form grid (one orientation)
    or a `solve()` call (both orientations), the latter batched through
    the shared pool when there are enough of them (§6.5)."""
    out = _FloorResults()
    solve_jobs: list[str] = []  # keys into `groups`, in order

    for key, group in groups.items():
        floor_length_mm = to_mm(inside_length_um + gap_um)
        floor_width_mm = to_mm(inside_width_um + gap_um)
        if group.label == "length_across":
            a_um, b_um = group.width_um, group.length_um
        else:
            a_um, b_um = group.length_um, group.width_um
        a_mm = to_mm(a_um + gap_um)
        b_mm = to_mm(b_um + gap_um)

        if not _passes_problem_size(floor_length_mm, floor_width_mm, a_mm, b_mm, group.height_mm):
            out[key] = (0, True, None, [], group.label, "FOOTPRINT_TOO_FINE")
            continue

        if group.label != "both":
            nx = (inside_length_um + gap_um) // (a_um + gap_um)
            ny = (inside_width_um + gap_um) // (b_um + gap_um)
            placements = _grid_floor(nx, ny, a_um, b_um, gap_um, inside_width_um)
            out[key] = (nx * ny, True, "column", placements, group.label, None)
            continue

        solve_jobs.append(key)

    if solve_jobs:
        pool_degraded = _dispatch_solve_jobs(
            solve_jobs, groups, gap_um, inside_length_um, inside_width_um, out, executor=executor
        )
        out.pool_degraded = pool_degraded

    return out


def _dispatch_solve_jobs(
    solve_keys: list[str],
    groups: dict[str, _FootprintGroup],
    gap_um: int,
    inside_length_um: int,
    inside_width_um: int,
    out: dict[str, Any],
    *,
    executor: Executor | None,
) -> bool:
    payloads = []
    for key in solve_keys:
        group = groups[key]
        payloads.append(
            json.dumps(
                {
                    "floor_length_mm": to_mm(inside_length_um + gap_um),
                    "floor_width_mm": to_mm(inside_width_um + gap_um),
                    "a_mm": to_mm(group.length_um + gap_um),
                    "b_mm": to_mm(group.width_um + gap_um),
                    "height_mm": group.height_mm,
                }
            )
        )

    pool_degraded = False
    if executor is not None and len(solve_keys) > _POOL_MIN_FOOTPRINTS:
        try:
            raw_results = list(executor.map(floor_job, payloads))
        except BrokenProcessPool:
            pool_degraded = True
            raw_results = [floor_job(payload) for payload in payloads]
    else:
        raw_results = [floor_job(payload) for payload in payloads]

    for key, raw in zip(solve_keys, raw_results, strict=True):
        parsed = json.loads(raw)
        placements = _true_placements_from_solve(parsed["placements"], gap_um, inside_width_um)
        out[key] = (
            parsed["floor_count"],
            parsed["proven_optimal"],
            parsed["family"],
            placements,
            groups[key].label,
            None,
        )

    return pool_degraded


def _finalize_result(
    *,
    load: UnitLoad,
    vehicle: Vehicle,
    gap_um: int,
    floor_count: int,
    proven_optimal: bool,
    family: str | None,
    placements_um: list[tuple[int, int, int, int]],
    orientations_label: str,
    max_payload_mg: int,
    fkey: str,
    layouts: dict[str, Layout],
    inside_length_um: int,
    inside_width_um: int,
    inside_height_um: int,
) -> LoadResult:
    length_um = q(load.length_mm)
    width_um = q(load.width_mm)
    height_um = q(load.height_mm)
    gross_mg = qw(load.gross_weight_kg)

    payload_count = max_payload_mg // gross_mg if gross_mg > 0 else 0
    count = min(floor_count, payload_count)
    limiting: str | None = "payload" if payload_count < floor_count else "floor"

    if count == 0:
        return LoadResult(
            key=load.key,
            count=0,
            floor_count=floor_count,
            payload_count=payload_count,
            units_per_vehicle=0,
            limiting=limiting,
            reason=None,
            turned_count=0,
            orientations=orientations_label,
            payload_used_kg=0.0,
            payload_used_frac=0.0,
            floor_used_frac=0.0,
            cube_used_frac=0.0,
            layout_key=None,
        )

    # §6.4 step 4: trim to `count`, dropping the placements nearest the
    # door (largest x + dx), ties broken by larger y.
    ordered = sorted(placements_um, key=lambda p: (p[0] + p[2], p[1]))
    kept = ordered[:count]

    turned_count = 0
    if length_um != width_um:
        turned_count = sum(1 for (_, _, dx, dy) in kept if dx == width_um and dy == length_um)

    payload_used_mg = count * gross_mg
    floor_area_um2 = count * length_um * width_um
    inside_area_um2 = inside_length_um * inside_width_um
    cube_um3 = floor_area_um2 * height_um
    inside_volume_um3 = inside_area_um2 * inside_height_um

    layout_key = f"{fkey}:{count}"
    if layout_key not in layouts:
        layouts[layout_key] = Layout(
            family=family or "column",
            proven_optimal=proven_optimal,
            placements=[
                Placement(x_mm=to_mm(x), y_mm=to_mm(y), dx_mm=to_mm(dx), dy_mm=to_mm(dy))
                for (x, y, dx, dy) in kept
            ],
        )

    return LoadResult(
        key=load.key,
        count=count,
        floor_count=floor_count,
        payload_count=payload_count,
        units_per_vehicle=count * load.units,
        limiting=limiting,
        reason=None,
        turned_count=turned_count,
        orientations=orientations_label,
        payload_used_kg=payload_used_mg / 1_000_000,
        payload_used_frac=round((payload_used_mg / 1_000_000) / vehicle.max_payload_kg, 6),
        floor_used_frac=round(floor_area_um2 / inside_area_um2, 6),
        cube_used_frac=round(cube_um3 / inside_volume_um3, 6),
        layout_key=layout_key,
    )
