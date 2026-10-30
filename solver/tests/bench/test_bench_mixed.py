"""Benchmarks for the mixed-pallet solver (task M-bench, spec criteria
7-8, §4.4, §11, triage rows A-I2/A-I3/A-I5/S-C1). Excluded from the
default `pytest` run by the `bench` marker/`addopts` in the repo-root
`pyproject.toml`; run explicitly with `make bench` or
`pytest -m bench solver/tests/bench/test_bench_mixed.py -s`.

Measured "in the shipped API configuration" (same convention as
`test_bench_casedesign.py`): a module-scoped `mixed_pool` fixture builds
the exact `ProcessPoolExecutor(min(4, os.cpu_count()), mp_context=spawn)`
`api/src/palletopt_api/main.py`'s lifespan handler builds, warmed with
one build before any timing. The pooled time is what's asserted against
a target; a serial time is also measured and printed for information
where useful.

## Criterion 7 (quality ceilings)

`PALLET_CEILINGS` pins each instance's measured pallet count as a `<=`
regression ceiling on the *shipped* portfolio (C3 flush support, C4
overlap-proportional crush) -- not the spike's own numbers (spec
criterion 7, S-C1: the spike predates C3 and its tol-0.15 ceiling was
already breached by flush support). `crush_limited` is the S-I3
instance: its own ceiling is paired with `crush_limited_no_crush`'s
smaller pallet count to prove the crush limit (not height or weight) is
what's binding.

## Criterion 8 (speed) and the worst-legal search

The 60-SKU/3,684-case instance (`random_60`) and the two named §4.4
stress instances (`sku150_near_20k_cases`, `near_2000_pallets_low_repeat`)
all measure comfortably inside their targets (1.0s / 5.0s) -- see the
assertions below.

`test_bench_mixed_worst_legal_request` is the task brief's "worst legal
request found by a short search": starting from the `many_small_leftovers`
shape (small footprints, non-layer-multiple quantities -- the spike's
own worst-quality instance) scaled to `MAX_SKUS=150` SKUs, a handful of
`qty_choices` bands were tried (`~/.hermes/cache/scratch/p4-mbench/
worst_search*.py`, not committed) at total quantities from ~1,900 to
~19,700 cases; every one of them -- not just the final choice --
measured between 8.9s and 11.0s, 2-3x over the 5.0s criterion-8 target,
reproducibly, at a quiet system load (1.9-3.9 fifteen-minute load
average throughout). M-bench's `meta.timings_ms` pinned the cause:
harvest (pooled) ~0.5s; `plans` (the 5-plan portfolio search in
`plans.py`, entirely serial, single-process) ~10s -- exactly spec risk
5 ("150 tiny SKUs near slice 1's limits could exceed 5s") materializing
at full severity, on a request legal by every §4.4 pre-search check.

Per R21 (controller ruling, task S6-perf): the target is met without
lowering any limit or changing any output (golden-hash identity pinned
in `solver/tests/mixed/test_mixed_golden_hashes.py`), by memoizing and
x-interval-pruning the flush-overlap geometry `can_add`/`crush_loads`/
`support_ok` recomputed from scratch on every probe (`stacking.py`) and
by running `run_portfolio`'s 5 independent plans concurrently on the
injected executor instead of serially (`plans.py`). Measured after
S6-perf (best-of-3, 4-worker pool): worst-legal pool time ~3.4-3.5s,
comfortably under the 5.0s target (serial, info only: ~8.1s, down from
M-bench's ~11.0s) -- see `task-S6-perf-report.md` for the full
before/after tables and profile. `test_bench_mixed_worst_legal_request`
now asserts the pass, same as every other criterion-8 case below.
"""

import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor

import pytest
from palletopt_solver.mixed.build import build_mixed_pallets
from palletopt_solver.mixed.limits import MAX_PALLETS, MAX_TOTAL_CASES, POOL_MIN_SKUS, raw_lower_bound
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedPalletResult, MixedSku
from palletopt_solver.mixed.skulayer import _sku_payload, harvest_job

from .mixed_instances import (
    GMA_CONSTRAINTS,
    GMA_PALLET,
    SPIKE_SIX,
    crush_limited,
    crush_limited_no_crush,
    many_small_150,
    near_2000_pallets_low_repeat,
    sku150_near_20k_cases,
)

# Criterion 7: measured pallet-count ceilings on the shipped portfolio
# (C3 flush support, C4 crush), not the spike's pre-C3 numbers (S-C1).
PALLET_CEILINGS: dict[str, int] = {
    "random_8": 22,
    "random_20": 66,
    # R25 (task S7): tightened -- a support-aware `stack/...` plan now
    # strictly wins these two (112 -> 111, 145 -> 144); never increases.
    "random_40": 111,
    "random_60": 144,
    "warehouse_12": 13,
    "many_small_50": 13,
}
CRUSH_LIMITED_CEILING = 4

TYPICAL_60SKU_TARGET_S = 1.0
STRESS_TARGET_S = 5.0

_WARMUP_RUNS = 1
_TIMED_RUNS = 3


@pytest.fixture(scope="module")
def mixed_pool():
    """The shipped API worker-pool configuration (spec §5.2): `min(4,
    os.cpu_count())` workers, `spawn` context, warmed with one build
    before any benchmark timing."""
    workers = min(4, os.cpu_count() or 1)
    executor = ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))
    build_mixed_pallets(SPIKE_SIX["random_8"], executor=executor)
    yield executor
    executor.shutdown(wait=True)


def _min_timing(
    inputs: MixedPalletInputs, *, executor: ProcessPoolExecutor | None
) -> tuple[float, MixedPalletResult]:
    for _ in range(_WARMUP_RUNS):
        build_mixed_pallets(inputs, executor=executor)
    best = None
    result = None
    for _ in range(_TIMED_RUNS):
        t0 = time.perf_counter()
        result = build_mixed_pallets(inputs, executor=executor)
        elapsed = time.perf_counter() - t0
        best = elapsed if best is None else min(best, elapsed)
    assert best is not None and result is not None
    return best, result


@pytest.mark.bench
def test_bench_mixed_quality(mixed_pool: ProcessPoolExecutor) -> None:
    """Criterion 7: each spike instance's pallet count, measured on the
    shipped portfolio, stays at or under its pinned ceiling. Bound ratio
    (pallets / lower_bound.value) is reported per instance."""
    print()
    header = (
        f"{'instance':<16}{'pallets':>8}{'ceiling':>9}{'builds':>8}"
        f"{'lower_bound':>13}{'ratio':>8}{'mixed':>7}"
    )
    print(header)
    for name, inputs in SPIKE_SIX.items():
        _elapsed, result = _min_timing(inputs, executor=mixed_pool)
        ceiling = PALLET_CEILINGS[name]
        lb = result.summary.lower_bound.value
        ratio = result.summary.pallets / lb if lb else float("nan")
        mark = "OK" if result.summary.pallets <= ceiling else "MISS"
        print(
            f"{name:<16}{result.summary.pallets:>8}{ceiling:>9}{result.summary.builds:>8}"
            f"{lb:>13}{ratio:>8.3f}{result.summary.mixed_layers:>7}  {mark}"
        )
        assert result.summary.pallets <= ceiling, (
            f"{name}: pallets {result.summary.pallets} exceeds the pinned ceiling {ceiling}"
        )


@pytest.mark.bench
def test_bench_mixed_crush_limited(mixed_pool: ProcessPoolExecutor) -> None:
    """Criterion 7 / S-I3: the crush-limited instance's pallet count,
    measured on the shipped portfolio, stays at or under its pinned
    ceiling, and the crush limit (not height or weight) is confirmed as
    what's binding by comparing against the same SKU with no crush
    limit at all (which the separate plan fits onto a single pallet)."""
    _elapsed, result = _min_timing(crush_limited(), executor=mixed_pool)
    _elapsed2, no_crush_result = _min_timing(crush_limited_no_crush(), executor=mixed_pool)
    print()
    print(
        f"crush_limited: pallets={result.summary.pallets} ceiling={CRUSH_LIMITED_CEILING}  "
        f"no_crush_limit: pallets={no_crush_result.summary.pallets}"
    )
    assert result.summary.pallets <= CRUSH_LIMITED_CEILING, (
        f"crush_limited: pallets {result.summary.pallets} exceeds the pinned ceiling {CRUSH_LIMITED_CEILING}"
    )
    # S-I3: removing only the crush limit (same SKU, same qty, same
    # height/weight budget) must shrink the pallet count -- proof that
    # crush, not height or weight, was the binding term for this SKU.
    assert no_crush_result.summary.pallets < result.summary.pallets, (
        "crush limit is not the binding constraint: removing it didn't reduce pallets "
        f"({no_crush_result.summary.pallets} vs {result.summary.pallets})"
    )


@pytest.mark.bench
def test_bench_mixed_typical_60sku(mixed_pool: ProcessPoolExecutor) -> None:
    """Criterion 8: the 60-SKU / 3,684-case instance (`random_60`,
    spike's own worst-case-scaling instance) <= 1.0s, measured with the
    shipped 4-worker pool."""
    inputs = SPIKE_SIX["random_60"]
    pool_elapsed, result = _min_timing(inputs, executor=mixed_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    print()
    print(f"{'case':<45}{'pool (s)':>10}{'target (s)':>12}{'serial (s, info)':>18}")
    mark = "OK" if pool_elapsed <= TYPICAL_60SKU_TARGET_S else "MISS"
    print(
        f"{'60-SKU / 3,684-case (random_60)':<45}{pool_elapsed:>10.4f}"
        f"{TYPICAL_60SKU_TARGET_S:>12.2f}{serial_elapsed:>18.4f}  {mark}"
    )
    assert pool_elapsed <= TYPICAL_60SKU_TARGET_S, (
        f"60-SKU target ({TYPICAL_60SKU_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


@pytest.mark.bench
def test_bench_mixed_150sku_near_cap(mixed_pool: ProcessPoolExecutor) -> None:
    """Criterion 8 / §4.4 `MAX_SKUS`: 150 SKUs with total qty just under
    `MAX_TOTAL_CASES` (19,928 cases) <= 5.0s, measured with the pool."""
    inputs = sku150_near_20k_cases()
    total_qty = sum(sku.qty for sku in inputs.skus)
    assert total_qty <= MAX_TOTAL_CASES
    pool_elapsed, result = _min_timing(inputs, executor=mixed_pool)
    print()
    mark = "OK" if pool_elapsed <= STRESS_TARGET_S else "MISS"
    print(
        f"150-SKU near-cap (qty={total_qty}): pool={pool_elapsed:.4f}s target={STRESS_TARGET_S:.2f}s "
        f"pallets={result.summary.pallets}  {mark}"
    )
    assert pool_elapsed <= STRESS_TARGET_S, (
        f"150-SKU near-cap target ({STRESS_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


@pytest.mark.bench
def test_bench_mixed_near_2000_pallets(mixed_pool: ProcessPoolExecutor) -> None:
    """Criterion 8 / §4.4 `MAX_PALLETS`: a near-cap, low-repeat instance
    (150 distinct SKUs, 1,990 cases, 1,990 built pallets) <= 5.0s,
    measured with the pool."""
    inputs = near_2000_pallets_low_repeat()
    raw = raw_lower_bound(inputs)
    assert raw <= MAX_PALLETS, f"near-2000-pallet fixture's own raw bound ({raw}) exceeds MAX_PALLETS"
    pool_elapsed, result = _min_timing(inputs, executor=mixed_pool)
    print()
    mark = "OK" if pool_elapsed <= STRESS_TARGET_S else "MISS"
    print(
        f"near-2000-pallet low-repeat: pool={pool_elapsed:.4f}s target={STRESS_TARGET_S:.2f}s "
        f"pallets={result.summary.pallets} builds={result.summary.builds}  {mark}"
    )
    assert pool_elapsed <= STRESS_TARGET_S, (
        f"near-2000-pallet target ({STRESS_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )
    assert result.summary.pallets <= MAX_PALLETS


@pytest.mark.bench
def test_bench_mixed_pool_min_skus_crossover() -> None:
    """Confirms `POOL_MIN_SKUS` against the measured serial-vs-pool
    crossover: calls `harvest_job` directly (bypassing the
    `classify_and_harvest` gate) across a small sweep of SKU counts, on
    simple, fixed-size SKUs so the comparison isolates pool overhead
    from per-SKU solve cost. Prints the full sweep; asserts only the
    property the chosen constant depends on -- the pool is not slower
    at `n = POOL_MIN_SKUS` than serial, and is measurably faster shortly
    above it (a looser check than pinning exact millisecond values,
    which would be flaky under CI scheduling noise)."""
    pallet = GMA_PALLET
    constraints = GMA_CONSTRAINTS

    def payload(i: int) -> str:
        sku = MixedSku(
            sku_id=f"x{i:03d}",
            length_mm=300.0 + i,
            width_mm=250.0 + i,
            height_mm=200.0,
            weight_kg=5.0,
            qty=20,
            allowed_upright=["H"],
        )
        return _sku_payload(sku, pallet, constraints.max_load_height_mm, constraints.max_gross_weight_kg)

    workers = min(4, os.cpu_count() or 1)
    executor = ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))
    warm_payloads = [payload(i) for i in range(4)]
    list(executor.map(harvest_job, warm_payloads))

    print()
    print(f"{'n_skus':>7}{'serial_s':>10}{'pool_s':>10}{'pool_faster':>13}")
    rows: dict[int, tuple[float, float]] = {}
    try:
        for n in sorted({1, POOL_MIN_SKUS, POOL_MIN_SKUS + 2, 4, 8, 16}):
            payloads = [payload(i) for i in range(n)]

            serial_times = []
            for _ in range(5):
                t0 = time.perf_counter()
                [harvest_job(p) for p in payloads]
                serial_times.append(time.perf_counter() - t0)

            pool_times = []
            for _ in range(5):
                t0 = time.perf_counter()
                list(executor.map(harvest_job, payloads))
                pool_times.append(time.perf_counter() - t0)

            serial, pooled = min(serial_times), min(pool_times)
            rows[n] = (serial, pooled)
            print(f"{n:>7}{serial:>10.4f}{pooled:>10.4f}{str(pooled < serial):>13}")
    finally:
        executor.shutdown(wait=True)

    serial_at_threshold, pool_at_threshold = rows[POOL_MIN_SKUS]
    assert pool_at_threshold <= serial_at_threshold * 1.2, (
        f"pool is not competitive with serial at POOL_MIN_SKUS={POOL_MIN_SKUS} "
        f"(serial={serial_at_threshold:.4f}s, pool={pool_at_threshold:.4f}s)"
    )
    serial_above, pool_above = rows[POOL_MIN_SKUS + 2]
    assert pool_above < serial_above, (
        f"pool is not faster than serial shortly above POOL_MIN_SKUS={POOL_MIN_SKUS} "
        f"(n={POOL_MIN_SKUS + 2}: serial={serial_above:.4f}s, pool={pool_above:.4f}s)"
    )


@pytest.mark.bench
def test_bench_mixed_worst_legal_request(mixed_pool: ProcessPoolExecutor) -> None:
    """The task brief's "worst legal request found by a short search"
    (see the module docstring for how the search was run): criterion 8's
    5.0s target, previously missed 2.2x (M-bench, NEEDS_CONTEXT), now
    asserted as a pass per R21 (task S6-perf) -- the flush-overlap
    memoization/pruning in `stacking.py` and the concurrent 5-plan
    portfolio in `plans.py` brought it comfortably under budget without
    lowering any §4.4 limit or changing any output (golden-hash identity:
    `solver/tests/mixed/test_mixed_golden_hashes.py`)."""
    inputs = many_small_150(5, [100, 110, 120])
    total_qty = sum(sku.qty for sku in inputs.skus)
    raw = raw_lower_bound(inputs)
    # Sanity: this instance is legal by every §4.4 pre-search check --
    # the timing assertion below is a real solve-time measurement, not
    # an input that should have been rejected before search.
    assert len(inputs.skus) <= 150
    assert total_qty <= MAX_TOTAL_CASES
    assert raw <= MAX_PALLETS

    pool_elapsed, result = _min_timing(inputs, executor=mixed_pool)
    serial_elapsed, _serial_result = _min_timing(inputs, executor=None)
    assert result.summary.pallets <= MAX_PALLETS
    mark = "OK" if pool_elapsed <= STRESS_TARGET_S else "MISS"
    print()
    print(
        f"worst-legal search result: SKUs={len(inputs.skus)} total_qty={total_qty} raw_bound={raw} "
        f"pallets={result.summary.pallets} pool={pool_elapsed:.4f}s target={STRESS_TARGET_S:.2f}s "
        f"serial(info)={serial_elapsed:.4f}s  {mark}"
    )
    print(f"  meta.timings_ms={result.meta.timings_ms}")
    assert pool_elapsed <= STRESS_TARGET_S, (
        f"worst-legal target ({STRESS_TARGET_S}s) missed: {pool_elapsed:.4f}s (R21, task S6-perf)"
    )


def _with_cog_limit(inputs: MixedPalletInputs, limit_mm: float) -> MixedPalletInputs:
    """Task S9 (B2): re-request `inputs` with `constraints.max_cog_offset_mm`
    set, ordinary pydantic construction against the public wire model."""
    constraints = MixedConstraints(
        max_load_height_mm=inputs.constraints.max_load_height_mm,
        max_gross_weight_kg=inputs.constraints.max_gross_weight_kg,
        min_support_frac=inputs.constraints.min_support_frac,
        max_cog_offset_mm=limit_mm,
    )
    return MixedPalletInputs(
        schema_version=inputs.schema_version,
        mode=inputs.mode,
        skus=inputs.skus,
        pallet=inputs.pallet,
        constraints=constraints,
    )


@pytest.mark.bench
def test_bench_mixed_worst_legal_request_with_cog_limit(mixed_pool: ProcessPoolExecutor) -> None:
    """Task S9 criterion 5: with a 100 mm `max_cog_offset_mm` limit on
    the worst legal instance, <= 5.0s pooled -- the same target as the
    no-limit case above, confirming B7's memoized per-layer moments
    (and the B7-adjacent `_column_k_respecting_balance` single-layer
    probe in `plans.separate_plan`) keep the limited path just as fast,
    not a separate, slower code path."""
    base_inputs = many_small_150(5, [100, 110, 120])
    inputs = _with_cog_limit(base_inputs, 100.0)

    pool_elapsed, result = _min_timing(inputs, executor=mixed_pool)
    serial_elapsed, _serial_result = _min_timing(inputs, executor=None)
    assert result.summary.pallets <= MAX_PALLETS
    mark = "OK" if pool_elapsed <= STRESS_TARGET_S else "MISS"
    print()
    print(
        f"worst-legal + 100mm cog limit: pallets={result.summary.pallets} "
        f"pool={pool_elapsed:.4f}s target={STRESS_TARGET_S:.2f}s serial(info)={serial_elapsed:.4f}s  {mark}"
    )
    assert pool_elapsed <= STRESS_TARGET_S, (
        f"worst-legal-with-100mm-limit target ({STRESS_TARGET_S}s) missed: {pool_elapsed:.4f}s (task S9)"
    )
