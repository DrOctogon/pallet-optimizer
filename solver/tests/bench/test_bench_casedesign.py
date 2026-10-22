"""Benchmarks for `design_cases` (task P7, spec §1 criterion 6 / §4.4).
Excluded from the default `pytest` run by the `bench` marker/`addopts`
in the repo-root `pyproject.toml`; run explicitly with `make bench`
(`pytest -m bench solver/tests/bench -s`) to see the timing table.

Each case times `design_cases()` serial (no executor; the P6 pipeline
never creates a pool itself, and this suite keeps pool experiments out
of the repo per global-constraints.md), min of 3 timed runs after 1
untimed warm-up run, matching `test_bench.py`'s convention.

The worst-legal case's spec target (<= 5.0 s) is for the *pooled* run
(`ProcessPoolExecutor(4)`); that number comes from a one-off scratch
script, not from this file, and is recorded in task-P7-report.md
alongside this file's serial numbers.
"""

import time

import pytest
from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign.limits import ordered_factorizations_count
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.casedesign.sweep import design_cases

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
WORST_LEGAL_POOL_TARGET_S = 5.0  # pooled; see task-P7-report.md for the measurement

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


def _min_timing(inputs: CaseDesignInputs):
    """Min of `_TIMED_RUNS` timed `design_cases()` calls after
    `_WARMUP_RUNS` untimed warm-up calls; returns `(best_seconds, last_result)`."""
    for _ in range(_WARMUP_RUNS):
        design_cases(inputs)
    best = None
    result = None
    for _ in range(_TIMED_RUNS):
        t0 = time.perf_counter()
        result = design_cases(inputs)
        elapsed = time.perf_counter() - t0
        best = elapsed if best is None else min(best, elapsed)
    assert best is not None and result is not None
    return best, result


def _print_row(label: str, elapsed: float, target: float) -> None:
    mark = "OK" if elapsed <= target else "MISS"
    print()
    print(f"{'case':<55}{'time (s)':>12}{'target (s)':>14}")
    print(f"{label:<55}{elapsed:>12.4f}{target:>14.2f}  {mark}")


@pytest.mark.bench
def test_bench_casedesign_typical() -> None:
    # Spec §1 criterion 6 "typical" case: product 100x50x200mm, count
    # [12], all six product orientations, GMA pallet.
    inputs = _request([12], 100.0, 50.0, 200.0, 0.5)
    elapsed, _result = _min_timing(inputs)
    _print_row("typical 100x50x200 count=12 (6 orient.) on GMA", elapsed, TYPICAL_TARGET_S)
    assert elapsed <= TYPICAL_TARGET_S, f"typical target ({TYPICAL_TARGET_S}s) missed: {elapsed:.4f}s"


@pytest.mark.bench
def test_bench_casedesign_range() -> None:
    # Spec §1 criterion 6 "range" case: counts 6-24, same product, all
    # six orientations, GMA pallet.
    inputs = _request(list(range(6, 25)), 100.0, 50.0, 200.0, 0.5)
    elapsed, _result = _min_timing(inputs)
    _print_row("range counts 6-24 (6 orient.) on GMA", elapsed, RANGE_TARGET_S)
    assert elapsed <= RANGE_TARGET_S, f"range target ({RANGE_TARGET_S}s) missed: {elapsed:.4f}s"


@pytest.mark.bench
def test_bench_casedesign_worst_legal() -> None:
    # Spec §1 criterion 6 "worst legal" case: `WORST_LEGAL_COUNTS` (60
    # counts) with a small product, all six orientations -- the
    # slowest search constructible inside the §4.4 raw-candidate cap.
    # This test only measures the serial number: the <= 5.0s target is
    # for the *pooled* run (ProcessPoolExecutor(4)), measured by a
    # one-off scratch script and recorded in task-P7-report.md, since
    # `design_cases` never creates its own pool (global-constraints.md:
    # "the API injects one") and pool experiments stay out of the repo.
    raw = sum(ordered_factorizations_count(n) for n in WORST_LEGAL_COUNTS) * len(_UPRIGHT_HWL) * 2
    assert raw <= climits.MAX_RAW_CANDIDATES, f"worst-legal fixture itself exceeds the cap: {raw:,}"

    inputs = _request(WORST_LEGAL_COUNTS, 40.0, 30.0, 20.0, 0.05)
    elapsed, result = _min_timing(inputs)
    print()
    print(
        f"worst legal (serial) 60 counts, small product (6 orient.) on GMA"
        f"{elapsed:>12.4f}s  pool target <= {WORST_LEGAL_POOL_TARGET_S:.2f}s "
        f"(measured separately, see task-P7-report.md)"
    )
    print(
        f"  raw_candidates={result.meta.raw_candidates} "
        f"distinct_candidates={result.meta.distinct_candidates} "
        f"solved={result.meta.solved} not_solved={result.meta.not_solved}"
    )
    # Sanity: the worst-legal fixture must actually reach the full solve
    # set, i.e. it genuinely stresses §4.4's MAX_PALLET_SOLVES cap.
    assert result.meta.solved == min(result.meta.distinct_candidates, climits.MAX_PALLET_SOLVES)
