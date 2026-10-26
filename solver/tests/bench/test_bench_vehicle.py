"""Benchmarks for `load_vehicle` (task I6, spec §1 criterion 8 /
§6.5a). Excluded from the default `pytest` run by the `bench`
marker/`addopts` in the repo-root `pyproject.toml`; run explicitly with
`make bench` (`pytest -m bench solver/tests/bench -s`) to see the
timing table.

Mirrors `test_bench_casedesign.py`/`test_bench_inner.py`: criterion 8
is measured "in the shipped API configuration" (the single 4-worker
pool `ProcessPoolExecutor(min(4, os.cpu_count()), mp_context=spawn)`
the API injects, §5.2), not serial. A module-scoped `vehicle_pool`
fixture builds and warms that executor with one `floor_job` call
before any timing (the vehicle-load analogue of `solve_job` warming,
since `load_vehicle` dispatches `floor_job` through the pool, not
`solve_job`). The pooled time is what's asserted; the serial time
(`executor=None`) is measured and printed for information only, since
`load_vehicle` itself never creates a pool.

Criterion 8 (spec §1): one vehicle x one standard pallet load
<= 0.2 s; worst legal vehicle request (§6.5: 50 near-minimum distinct
footprints on a 20,000 x 3,500 mm floor) <= 5.0 s (spec §6.5a records
3.3 s as the controller's own measurement for this scenario). No
`spike/vehicle_limits.py` exists in this worktree (not carried over
from the controller's scratch probes), so the worst-legal fixture here
is this task's own near-minimum-footprint construction: 50 loads with
near-square odd footprints `a x (a+1.3)` mm, `a=300+10*i`,
for `i` in 0..49. These include size-check rejections as in §6.5a;
accepted footprints need real floor solves. The original spike is not
available, so this is a documented reconstruction, not an exact replay.
"""

from __future__ import annotations

import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor

import pytest
from palletopt_solver.vehicle.load import floor_job, load_vehicle
from palletopt_solver.vehicle.models import UnitLoad, Vehicle, VehicleLoadInputs
from palletopt_solver.vehicle.presets import VEHICLE_PRESETS

SINGLE_LOAD_TARGET_S = 0.2
WORST_LEGAL_TARGET_S = 5.0

_WARMUP_RUNS = 1
_TIMED_RUNS = 3


def _preset(key: str) -> Vehicle:
    return next(p for p in VEHICLE_PRESETS if p.key == key)


def _warm_floor_job_payload() -> str:
    """A tiny, trivial floor-packing payload -- the `floor_job`
    analogue of `test_bench_casedesign.py`'s `solve_job` pool warm-up.
    """
    import json

    return json.dumps(
        {
            "floor_length_mm": 1220.0,
            "floor_width_mm": 1020.0,
            "a_mm": 300.0,
            "b_mm": 300.0,
            "height_mm": 100.0,
        }
    )


@pytest.fixture(scope="module")
def vehicle_pool():
    """The shipped API worker-pool configuration (spec §5.2), warmed
    with one trivial floor solve before any benchmark timing -- the
    same `app.state.case_executor` the API injects into both
    `design_cases_v3` and `load_vehicle`.
    """
    workers = min(4, os.cpu_count() or 1)
    executor = ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))
    executor.submit(floor_job, _warm_floor_job_payload()).result()
    yield executor
    executor.shutdown(wait=True)


def _min_timing(inputs: VehicleLoadInputs, *, executor: ProcessPoolExecutor | None):
    for _ in range(_WARMUP_RUNS):
        load_vehicle(inputs, executor=executor)
    best = None
    result = None
    for _ in range(_TIMED_RUNS):
        t0 = time.perf_counter()
        result = load_vehicle(inputs, executor=executor)
        elapsed = time.perf_counter() - t0
        best = elapsed if best is None else min(best, elapsed)
    assert best is not None and result is not None
    return best, result


def _print_row(label: str, pool_elapsed: float, target: float, serial_elapsed: float) -> None:
    mark = "OK" if pool_elapsed <= target else "MISS"
    print()
    print(f"{'case':<60}{'pool (s)':>10}{'target (s)':>12}{'serial (s, info)':>18}")
    print(f"{label:<60}{pool_elapsed:>10.4f}{target:>12.2f}{serial_elapsed:>18.4f}  {mark}")


@pytest.mark.bench
def test_bench_vehicle_single_standard_load(vehicle_pool: ProcessPoolExecutor) -> None:
    # One vehicle x one standard pallet load: `test_load.py`'s own
    # "starter load" fixture (53' dry van, GMA footprint, 50 units per
    # pallet, 1524mm tall) -- a single distinct footprint, so it never
    # reaches the pool dispatch threshold (`_POOL_MIN_FOOTPRINTS = 8`)
    # and runs in-process either way; still timed through the pool
    # fixture for parity with the other criterion 8 cases.
    load = UnitLoad(
        key="load-1", length_mm=1219.2, width_mm=1016.0, height_mm=1524.0, gross_weight_kg=520.72, units=50
    )
    inputs = VehicleLoadInputs(
        schema_version=1,
        mode="vehicle_load",
        vehicle=_preset("us-53-van"),
        loads=[load],
        gap_mm=0.0,
        allow_rotation=True,
    )
    pool_elapsed, _result = _min_timing(inputs, executor=vehicle_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    _print_row(
        "single standard load: GMA pallet x50 on 53' dry van",
        pool_elapsed,
        SINGLE_LOAD_TARGET_S,
        serial_elapsed,
    )
    assert pool_elapsed <= SINGLE_LOAD_TARGET_S, (
        f"single-load target ({SINGLE_LOAD_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


def _near_minimum_footprint_vehicle() -> Vehicle:
    # Full §6.1 Dims3 bounds: inside length 20,000mm, width 3,500mm
    # (the spec §6.5a scenario). Height and door generous so no load
    # fails the height/door checks before reaching the floor solve.
    return Vehicle(
        key="worst-legal-custom",
        name="Worst legal custom",
        kind="custom",
        inside_mm={"length": 20000.0, "width": 3500.0, "height": 2600.0},
        door_mm={"width": 3500.0, "height": 2600.0},
        max_payload_kg=60000.0,
        source="",
    )


def _near_minimum_footprint_loads(n: int = 50) -> list[UnitLoad]:
    # Reconstruct the odd near-square sweep described in spec §6.5a.
    return [
        UnitLoad(
            key=f"load-{i}",
            length_mm=300.0 + 10 * i,
            width_mm=301.3 + 10 * i,
            height_mm=1000.0,
            gross_weight_kg=1.0,
            units=1,
        )
        for i in range(n)
    ]


@pytest.mark.bench
def test_bench_vehicle_worst_legal(vehicle_pool: ProcessPoolExecutor) -> None:
    vehicle = _near_minimum_footprint_vehicle()
    loads = _near_minimum_footprint_loads(50)
    inputs = VehicleLoadInputs(
        schema_version=1, mode="vehicle_load", vehicle=vehicle, loads=loads, gap_mm=0.0, allow_rotation=True
    )
    pool_elapsed, result = _min_timing(inputs, executor=vehicle_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    print(f"  accepted={sum(row.reason is None for row in result.loads)} of {len(result.loads)}")
    _print_row(
        "worst legal: 50 near-square odd footprints on 20000x3500",
        pool_elapsed,
        WORST_LEGAL_TARGET_S,
        serial_elapsed,
    )
    print(
        f"  distinct_footprints={result.meta.distinct_footprints} pool_degraded={result.meta.pool_degraded}"
    )
    assert result.meta.distinct_footprints == 50, "fixture must actually exercise the full §6.5 footprint cap"
    assert pool_elapsed <= WORST_LEGAL_TARGET_S, (
        f"worst-legal target ({WORST_LEGAL_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )
