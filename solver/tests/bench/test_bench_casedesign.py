"""Benchmarks for `design_cases` (task P7, spec §1 criterion 6 / §4.4).
Excluded from the default `pytest` run by the `bench` marker/`addopts`
in the repo-root `pyproject.toml`; run explicitly with `make bench`
(`pytest -m bench solver/tests/bench -s`) to see the timing table.

Fix round 1 (controller ruling, spec §11a): criterion 6 is measured "in
the shipped API configuration", i.e. with the 4-worker pool of §5.2, not
serial. Each case times `design_cases(..., executor=pool)` against a
module-scoped `case_pool` fixture that builds the exact same
`ProcessPoolExecutor(min(4, os.cpu_count()), mp_context=spawn)` as
`api/src/palletopt_api/main.py`'s lifespan handler, and warms it with one
solve the same way, before any timing. The pooled time is what's
asserted against the target; the serial time (no executor) is still
measured and printed on the same row, for information only -- it is
never asserted, since `design_cases` itself never creates a pool
(global-constraints.md: "the API injects one").
"""

import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest
from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign.limits import ordered_factorizations_count
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.casedesign.sweep import design_cases, solve_job

# GMA 48x40 in pallet (spec §4.4 presets), copied as a plain dict from
# api/src/palletopt_api/presets.py / test_bench.py's PRESETS[0] so this
# suite never imports from palletopt_api (solver is a pure library).
_GMA_PALLET = {
    "name": "GMA 48\u00d740 in",
    "length_mm": 1219.2,
    "width_mm": 1016.0,
    "height_mm": 152.4,
    "weight_kg": 21.8,
}

_UPRIGHT_HWL = ["H", "W", "L"]  # "all six orientations" = 2 * |allowed_upright| = 6

# The 60 most-composite counts (1..500) that fit under the raw-candidate
# cap at 6 orientations (spec §4.4: `MAX_RAW_CANDIDATES = 20_000`), found
# by a greedy swap search over `ordered_factorizations_count` (task P7
# scratch probe): raw = 19,986 <= 20,000, i.e. legal by 14 candidates.
WORST_LEGAL_COUNTS: list[int] = [
    60,
    73,
    79,
    83,
    89,
    97,
    101,
    103,
    107,
    109,
    113,
    120,
    127,
    144,
    151,
    157,
    163,
    167,
    168,
    173,
    179,
    180,
    181,
    191,
    192,
    193,
    197,
    199,
    211,
    216,
    223,
    227,
    229,
    233,
    239,
    240,
    241,
    251,
    252,
    264,
    270,
    280,
    288,
    300,
    312,
    324,
    336,
    360,
    378,
    384,
    396,
    400,
    408,
    420,
    432,
    440,
    450,
    456,
    468,
    480,
]

TYPICAL_TARGET_S = 1.0
RANGE_TARGET_S = 2.0
WORST_LEGAL_TARGET_S = 5.0

_WARMUP_RUNS = 1
_TIMED_RUNS = 3


def _request(
    counts: list[int], length_mm: float, width_mm: float, height_mm: float, weight_kg: float
) -> CaseDesignInputs:
    return CaseDesignInputs.model_validate(
        {
            "schema_version": 2,
            "mode": "case_design",
            "product": {
                "length_mm": length_mm,
                "width_mm": width_mm,
                "height_mm": height_mm,
                "weight_kg": weight_kg,
                "allowed_upright": _UPRIGHT_HWL,
            },
            "case": {
                "style": "rsc",
                "board": {
                    "key": "c",
                    "name": "C flute single wall",
                    "caliper_mm": 4.0,
                    "grammage_gsm": 481.6,
                },
                "allowed_upright": _UPRIGHT_HWL,
            },
            "sizing": {"kind": "search", "counts": counts},
            "pallet": _GMA_PALLET,
            "constraints": {
                "max_load_height_mm": 1524.0,
                "max_gross_weight_kg": 997.9032,
            },
        }
    )


def _contract_solve_request_path() -> Path:
    """`docs/contract/solve-request.v1.example.json`, used to warm the
    pool with one trivial solve -- exactly what `api/src/palletopt_api/
    main.py`'s lifespan handler does at API startup (spec §5.2).
    Duplicated here (not imported from `palletopt_api`) because `solver`
    is a pure library and never imports the API package.
    """
    return Path(__file__).resolve().parents[3] / "docs" / "contract" / "solve-request.v1.example.json"


@pytest.fixture(scope="module")
def case_pool():
    """The shipped API worker-pool configuration (spec §5.2; criterion 6
    is measured against this per the spec §11a build-time amendment):
    `ProcessPoolExecutor(min(4, os.cpu_count()), mp_context=spawn)`,
    warmed with one solve before any benchmark timing, same as `main.py`'s
    lifespan handler warms it at API startup.
    """
    workers = min(4, os.cpu_count() or 1)
    executor = ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))
    payload = _contract_solve_request_path().read_text(encoding="utf-8")
    executor.submit(solve_job, payload, False).result()
    yield executor
    executor.shutdown(wait=True)


def _min_timing(inputs: CaseDesignInputs, *, executor: ProcessPoolExecutor | None):
    """Min of `_TIMED_RUNS` timed `design_cases()` calls after
    `_WARMUP_RUNS` untimed warm-up calls; returns `(best_seconds, last_result)`.
    `executor=None` times the serial path; a `case_pool` times the pooled
    (shipped API) path."""
    for _ in range(_WARMUP_RUNS):
        design_cases(inputs, executor=executor)
    best = None
    result = None
    for _ in range(_TIMED_RUNS):
        t0 = time.perf_counter()
        result = design_cases(inputs, executor=executor)
        elapsed = time.perf_counter() - t0
        best = elapsed if best is None else min(best, elapsed)
    assert best is not None and result is not None
    return best, result


def _print_row(label: str, pool_elapsed: float, target: float, serial_elapsed: float) -> None:
    mark = "OK" if pool_elapsed <= target else "MISS"
    print()
    print(f"{'case':<55}{'pool (s)':>10}{'target (s)':>12}{'serial (s, info)':>18}")
    print(f"{label:<55}{pool_elapsed:>10.4f}{target:>12.2f}{serial_elapsed:>18.4f}  {mark}")


@pytest.mark.bench
def test_bench_casedesign_typical(case_pool: ProcessPoolExecutor) -> None:
    # Spec §1 criterion 6 "typical" case: product 100x50x200mm, count
    # [12], all six product orientations, GMA pallet. Measured "in the
    # shipped API configuration" (spec §11a) -- i.e. with the pool.
    inputs = _request([12], 100.0, 50.0, 200.0, 0.5)
    pool_elapsed, _result = _min_timing(inputs, executor=case_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    label = "typical 100x50x200 count=12 (6 orient.) on GMA"
    _print_row(label, pool_elapsed, TYPICAL_TARGET_S, serial_elapsed)
    assert pool_elapsed <= TYPICAL_TARGET_S, (
        f"typical target ({TYPICAL_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


@pytest.mark.bench
def test_bench_casedesign_range(case_pool: ProcessPoolExecutor) -> None:
    # Spec §1 criterion 6 "range" case: counts 6-24, same product, all
    # six orientations, GMA pallet. Measured "in the shipped API
    # configuration" (spec §11a) -- i.e. with the pool.
    inputs = _request(list(range(6, 25)), 100.0, 50.0, 200.0, 0.5)
    pool_elapsed, _result = _min_timing(inputs, executor=case_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    _print_row("range counts 6-24 (6 orient.) on GMA", pool_elapsed, RANGE_TARGET_S, serial_elapsed)
    assert pool_elapsed <= RANGE_TARGET_S, f"range target ({RANGE_TARGET_S}s) missed: {pool_elapsed:.4f}s"


@pytest.mark.bench
def test_bench_casedesign_worst_legal(case_pool: ProcessPoolExecutor) -> None:
    # Spec §1 criterion 6 "worst legal" case: `WORST_LEGAL_COUNTS` (60
    # counts) with a small product, all six orientations -- the
    # slowest search constructible inside the §4.4 raw-candidate cap.
    # Measured "in the shipped API configuration" (spec §11a) -- i.e.
    # with the pool; the serial number is still measured and printed,
    # for information only.
    raw = sum(ordered_factorizations_count(n) for n in WORST_LEGAL_COUNTS) * len(_UPRIGHT_HWL) * 2
    assert raw <= climits.MAX_RAW_CANDIDATES, f"worst-legal fixture itself exceeds the cap: {raw:,}"

    inputs = _request(WORST_LEGAL_COUNTS, 40.0, 30.0, 20.0, 0.05)
    pool_elapsed, result = _min_timing(inputs, executor=case_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    _print_row(
        "worst legal 60 counts, small product (6 orient.) on GMA",
        pool_elapsed,
        WORST_LEGAL_TARGET_S,
        serial_elapsed,
    )
    print(
        f"  raw_candidates={result.meta.raw_candidates} "
        f"distinct_candidates={result.meta.distinct_candidates} "
        f"solved={result.meta.solved} not_solved={result.meta.not_solved}"
    )
    assert pool_elapsed <= WORST_LEGAL_TARGET_S, (
        f"worst-legal target ({WORST_LEGAL_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )
    # Sanity: the worst-legal fixture must actually reach the full solve
    # set, i.e. it genuinely stresses §4.4's MAX_PALLET_SOLVES cap. A
    # pallet-solved candidate with zero pallet solutions is excluded as
    # `NO_PALLET_FIT` (spec §11a) rather than counted as `solved`, so the
    # cap is reached by `solved` plus those exclusions, not by `solved`
    # alone.
    no_pallet_fit = sum(1 for e in result.excluded if e.reason == "NO_PALLET_FIT")
    attempted_cap = min(result.meta.distinct_candidates, climits.MAX_PALLET_SOLVES)
    assert result.meta.solved + no_pallet_fit == attempted_cap
