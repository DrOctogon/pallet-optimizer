"""Benchmarks for the freight estimate's `trucks_53ft` paths (spec §5.1,
task 2). Excluded from the default `pytest` run by the `bench`
marker/`addopts` in the repo-root `pyproject.toml`; run explicitly with
`pytest -m bench solver/tests/bench/test_bench_shipping.py -s`.

Both cases run `shipment_estimate` with no executor (serial, in-process),
matching the spec's "serial" wording for this budget -- `freight.py`
never passes a pool to `load_vehicle`.
"""

from __future__ import annotations

import random
import time

import pytest
from palletopt_solver.shipping.freight import shipment_estimate
from palletopt_solver.shipping.models import HandlingUnitIn
from palletopt_solver.shipping.rules import RULES_2026

# Spec §5.1 as revised by controller ruling R7 (measured 2026-10-29): the
# load_vehicle path's cost is per footprint and spikes on small odd
# footprints (a single 903x680 mm unit took 507 ms), so a footprint-count
# gate can't bound the worst case -- 2 awkward footprints already hit
# 624 ms. The worst case is budgeted at 1.0 s instead (measured 0.87 s at 8),
# and standard pallet sizes must stay fast.
LOAD_VEHICLE_TARGET_S = 1.0
STANDARD_PALLETS_TARGET_S = 0.1
CLOSED_FORM_TARGET_S = 0.02

_WARMUP_RUNS = 1
_TIMED_RUNS = 3


def _min_timing(hus: list[HandlingUnitIn]) -> float:
    for _ in range(_WARMUP_RUNS):
        shipment_estimate(hus, RULES_2026)
    best = None
    for _ in range(_TIMED_RUNS):
        t0 = time.perf_counter()
        shipment_estimate(hus, RULES_2026)
        elapsed = time.perf_counter() - t0
        best = elapsed if best is None else min(best, elapsed)
    assert best is not None
    return best


def _print_row(label: str, elapsed: float, target: float) -> None:
    mark = "OK" if elapsed <= target else "MISS"
    print()
    print(f"{'case':<60}{'elapsed (s)':>12}{'target (s)':>12}")
    print(f"{label:<60}{elapsed:>12.4f}{target:>12.2f}  {mark}")


def _awkward_footprints(n: int, *, seed: int) -> list[HandlingUnitIn]:
    """`n` distinct, awkward footprints (random sides 300-1,400 mm,
    staying inside `UnitLoad`'s own 300..5,000 mm range), 20 units each.
    """
    rng = random.Random(seed)
    hus = []
    for i in range(n):
        length_mm = rng.uniform(300.0, 1400.0)
        width_mm = rng.uniform(300.0, 1400.0)
        height_mm = rng.uniform(800.0, 1800.0)
        weight_kg = rng.uniform(100.0, 800.0)
        hus.append(
            HandlingUnitIn(
                ref=f"H{i}",
                length_mm=length_mm,
                width_mm=width_mm,
                height_mm=height_mm,
                weight_kg=weight_kg,
                count=20,
            )
        )
    return hus


@pytest.mark.bench
def test_bench_load_vehicle_path_8_awkward_footprints() -> None:
    # 8 distinct footprints: within `trucks_load_vehicle_max_footprints`
    # (8), so `shipment_estimate` takes the `load_vehicle` ("approximate"
    # multi-line) path, run serially (no executor).
    hus = _awkward_footprints(8, seed=20261029)
    elapsed = _min_timing(hus)
    _print_row("load_vehicle: 8 awkward footprints, 20 units each", elapsed, LOAD_VEHICLE_TARGET_S)
    assert elapsed <= LOAD_VEHICLE_TARGET_S, (
        f"load_vehicle path took {elapsed:.4f}s for 8 footprints, over the {LOAD_VEHICLE_TARGET_S}s "
        "budget (spec §5.1, ruling R7)"
    )


@pytest.mark.bench
def test_bench_load_vehicle_path_8_standard_pallets() -> None:
    # The common case: 8 distinct real-world pallet footprints (GMA, EUR,
    # ISO 1200x1000, square and US variants) on the load_vehicle path.
    sizes = [
        (1219.2, 1016.0),
        (1200.0, 800.0),
        (1200.0, 1000.0),
        (1016.0, 1016.0),
        (1219.2, 1219.2),
        (1140.0, 1140.0),
        (1066.8, 1066.8),
        (1219.2, 1066.8),
    ]
    hus = [
        HandlingUnitIn(
            ref=f"P{i}", length_mm=length, width_mm=width, height_mm=1500.0, weight_kg=500.0, count=10
        )
        for i, (length, width) in enumerate(sizes)
    ]
    elapsed = _min_timing(hus)
    _print_row("load_vehicle: 8 standard pallet footprints", elapsed, STANDARD_PALLETS_TARGET_S)
    assert elapsed <= STANDARD_PALLETS_TARGET_S, (
        f"load_vehicle path took {elapsed:.4f}s for 8 standard pallet footprints, over the "
        f"{STANDARD_PALLETS_TARGET_S}s budget (spec §5.1, ruling R7)"
    )


@pytest.mark.bench
def test_bench_closed_form_path_60_lines() -> None:
    # 60 distinct footprints: over the max-footprints gate, so
    # `shipment_estimate` takes the closed-form ("rough") path.
    hus = _awkward_footprints(60, seed=20261030)
    elapsed = _min_timing(hus)
    _print_row("closed-form: 60 lines", elapsed, CLOSED_FORM_TARGET_S)
    assert elapsed <= CLOSED_FORM_TARGET_S, (
        f"closed-form path took {elapsed:.4f}s for 60 lines, over the {CLOSED_FORM_TARGET_S}s budget "
        "(spec §5.1)"
    )
