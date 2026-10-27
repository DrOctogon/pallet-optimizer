"""Benchmarks for `design_cases_v3` (task I6, spec §1 criterion 8 /
§4.6 / §6.5a). Excluded from the default `pytest` run by the `bench`
marker/`addopts` in the repo-root `pyproject.toml`; run explicitly with
`make bench` (`pytest -m bench solver/tests/bench -s`) to see the
timing table.

Mirrors `test_bench_casedesign.py`'s fix-round-1 pattern exactly:
criterion 8 is measured "in the shipped API configuration" (the single
4-worker pool `ProcessPoolExecutor(min(4, os.cpu_count()), mp_context=
spawn)` the API injects, §5.2), not serial. Each asserted case times
`design_cases_v3(..., executor=pool)` against a module-scoped
`inner_pool` fixture built and warmed exactly like `main.py`'s lifespan
handler warms the real one (one trivial `solve_job` call through the
pool before any timing). The pooled time is what's asserted; the
serial time (`executor=None`) is measured and printed on the same row
for information only, since `design_cases_v3` itself never creates a
pool (global-constraints.md: "the API injects one").

Criterion 8 (spec §1, controller-amended per R10):
  - Fixed inner: the Phase 2 targets, with inners as the unit
    (typical <= 1.0 s, count range 6-24 <= 2.0 s, worst legal <= 5.0 s).
  - Designed inner: typical (6 per inner x 4 per case, upright product)
    <= 2.0 s; range (units per inner 2-12 x inners per case 2-12,
    upright) <= 3.0 s; worst legal under §4.6 (search near
    MAX_JOINT_RAW, all-orientation/upright mixes, keeping the slowest
    found) <= 5.0 s.

R10 (controller ruling, global-constraints.md) additionally asks I6 to
add small-product bench cases (30x20x10mm and 60x40x20mm, Designed 6x4
upright; 30x20x10 [2,4]x[2,4] all uprights) and report timings plus a
profile and a recommended mitigation with numbers -- those cases are
measured against unchanged targets, not exempted by product size.
R10 authorizes measurement, not production solver changes.
"""

from __future__ import annotations

import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest
from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign.limits import ordered_factorizations_count
from palletopt_solver.casedesign.sweep import solve_job
from palletopt_solver.innerdesign import limits as ilimits
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from palletopt_solver.innerdesign.sweep import design_cases_v3

_UPRIGHT_HWL = ["H", "W", "L"]  # "all six orientations" = 2 * |allowed_upright| = 6

_GMA_PALLET = {
    "name": "GMA 48\u00d740 in",
    "length_mm": 1219.2,
    "width_mm": 1016.0,
    "height_mm": 152.4,
    "weight_kg": 21.8,
}

_SBS_18 = {"key": "sbs-18", "name": "SBS 18 pt", "caliper_mm": 0.457, "grammage_gsm": 396.0, "derived": False}
_C_FLUTE = {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6}

# Same 60 most-composite counts (1..500) under the §4.4 raw cap at 6
# orientations as `test_bench_casedesign.py`'s `WORST_LEGAL_COUNTS`
# (raw = 19,986 <= 20,000 legal by 14 candidates): a Fixed inner's
# case-level raw count uses `O_i = 2 * |inner.allowed_upright|` in
# place of the product's orientations (spec §4.6 rule 4), and `O_i = 6`
# here too (inner.allowed_upright = HWL), so the same list applies
# unchanged -- duplicated rather than imported (this suite never
# imports from another test module, mirroring `test_bench_casedesign.py`'s
# own "never imports from palletopt_api" discipline).
WORST_LEGAL_COUNTS: list[int] = [
    60, 73, 79, 83, 89, 97, 101, 103, 107, 109, 113, 120, 127, 144, 151,
    157, 163, 167, 168, 173, 179, 180, 181, 191, 192, 193, 197, 199, 211,
    216, 223, 227, 229, 233, 239, 240, 241, 251, 252, 264, 270, 280, 288,
    300, 312, 324, 336, 360, 378, 384, 396, 400, 408, 420, 432, 440, 450,
    456, 468, 480,
]  # fmt: skip

FIXED_TYPICAL_TARGET_S = 1.0
FIXED_RANGE_TARGET_S = 2.0
FIXED_WORST_LEGAL_TARGET_S = 5.0
DESIGNED_TYPICAL_TARGET_S = 2.0
DESIGNED_RANGE_TARGET_S = 3.0
DESIGNED_WORST_LEGAL_TARGET_S = 5.0

# R11 (controller ruling, global-constraints.md): criterion 8's Designed
# typical/range targets above apply to the spec's own reference products.
# The R10 tiny-product stress rows in `test_bench_small_product_measurement`
# (30x20x10mm on a full pallet) are recorded measurements, not product speed
# targets -- these are regression ceilings only, generous enough to catch a
# real slowdown without gating on noisy small-product solve cost.
SMALL_PRODUCT_TYPICAL_CEILING_S = 25.0
SMALL_PRODUCT_RANGE_CEILING_S = 200.0

_WARMUP_RUNS = 1
_TIMED_RUNS = 3


def _request(
    *,
    product_dims_mm: tuple[float, float, float],
    weight_kg: float,
    case_counts: list[int],
    inner: dict,
    product_upright: list[str] = _UPRIGHT_HWL,
    case_upright: list[str] = _UPRIGHT_HWL,
) -> CaseDesignInputsV3:
    length_mm, width_mm, height_mm = product_dims_mm
    return CaseDesignInputsV3.model_validate(
        {
            "schema_version": 3,
            "mode": "case_design",
            "product": {
                "length_mm": length_mm,
                "width_mm": width_mm,
                "height_mm": height_mm,
                "weight_kg": weight_kg,
                "allowed_upright": product_upright,
            },
            "case": {"style": "rsc", "board": _C_FLUTE, "allowed_upright": case_upright},
            "sizing": {"kind": "search", "counts": case_counts},
            "pallet": _GMA_PALLET,
            "constraints": {"max_load_height_mm": 1524.0, "max_gross_weight_kg": 997.9032},
            "inner": inner,
        }
    )


def _fixed_inner(
    *, inside_mm: tuple[float, float, float], units: int, upright: list[str] = _UPRIGHT_HWL
) -> dict:
    length_mm, width_mm, height_mm = inside_mm
    return {
        "style": "rte",
        "board": _SBS_18,
        "allowed_upright": upright,
        "sizing": {
            "kind": "fixed",
            "basis": "inside",
            "dims_mm": {"length": length_mm, "width": width_mm, "height": height_mm},
            "units": units,
        },
    }


def _designed_inner(*, units_per_inner: list[int], upright: list[str] = _UPRIGHT_HWL) -> dict:
    return {
        "style": "rte",
        "board": _SBS_18,
        "allowed_upright": upright,
        "sizing": {"kind": "designed", "units_per_inner": units_per_inner},
    }


def _contract_solve_request_path() -> Path:
    """`docs/contract/solve-request.v1.example.json` (see
    `test_bench_casedesign.py`'s identical helper): duplicated here so
    this suite never imports `palletopt_api` (solver is a pure library).
    """
    return Path(__file__).resolve().parents[3] / "docs" / "contract" / "solve-request.v1.example.json"


@pytest.fixture(scope="module")
def inner_pool():
    """The shipped API worker-pool configuration (spec §5.2), warmed
    with one solve before any benchmark timing -- the same executor
    the API injects into `design_cases_v3` and `load_vehicle` alike
    (`api/src/palletopt_api/main.py`'s single `app.state.case_executor`).
    """
    workers = min(4, os.cpu_count() or 1)
    executor = ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))
    payload = _contract_solve_request_path().read_text(encoding="utf-8")
    executor.submit(solve_job, payload, False).result()
    yield executor
    executor.shutdown(wait=True)


def _min_timing(inputs: CaseDesignInputsV3, *, executor: ProcessPoolExecutor | None):
    for _ in range(_WARMUP_RUNS):
        design_cases_v3(inputs, executor=executor)
    best = None
    result = None
    for _ in range(_TIMED_RUNS):
        t0 = time.perf_counter()
        result = design_cases_v3(inputs, executor=executor)
        elapsed = time.perf_counter() - t0
        best = elapsed if best is None else min(best, elapsed)
    assert best is not None and result is not None
    return best, result


def _print_row(label: str, pool_elapsed: float, target: float, serial_elapsed: float) -> None:
    mark = "OK" if pool_elapsed <= target else "MISS"
    print()
    print(f"{'case':<60}{'pool (s)':>10}{'target (s)':>12}{'serial (s, info)':>18}")
    print(f"{label:<60}{pool_elapsed:>10.4f}{target:>12.2f}{serial_elapsed:>18.4f}  {mark}")


# --- Fixed inner: Phase 2 targets with inners as the unit ------------------


@pytest.mark.bench
def test_bench_fixed_inner_typical(inner_pool: ProcessPoolExecutor) -> None:
    # Fixed inner that holds 6 of a 100x50x200mm product in a 3x2x1 grid
    # (inside 301x101x201mm, the same fixture as I3/I5's
    # `test_criterion1_fixed_then_search`); case Search [12] (Phase 2's
    # own "typical" count), all six orientations both levels.
    inner = _fixed_inner(inside_mm=(301.0, 101.0, 201.0), units=6)
    inputs = _request(product_dims_mm=(100.0, 50.0, 200.0), weight_kg=0.5, case_counts=[12], inner=inner)
    pool_elapsed, _result = _min_timing(inputs, executor=inner_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    _print_row(
        "fixed inner typical: 6-unit inner (100x50x200), case count=12",
        pool_elapsed,
        FIXED_TYPICAL_TARGET_S,
        serial_elapsed,
    )
    assert pool_elapsed <= FIXED_TYPICAL_TARGET_S, (
        f"fixed-inner typical target ({FIXED_TYPICAL_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


@pytest.mark.bench
def test_bench_fixed_inner_range(inner_pool: ProcessPoolExecutor) -> None:
    # Same Fixed inner, case Search counts 6-24 (Phase 2's "range").
    inner = _fixed_inner(inside_mm=(301.0, 101.0, 201.0), units=6)
    inputs = _request(
        product_dims_mm=(100.0, 50.0, 200.0), weight_kg=0.5, case_counts=list(range(6, 25)), inner=inner
    )
    pool_elapsed, _result = _min_timing(inputs, executor=inner_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    _print_row(
        "fixed inner range: 6-unit inner (100x50x200), case counts 6-24",
        pool_elapsed,
        FIXED_RANGE_TARGET_S,
        serial_elapsed,
    )
    assert pool_elapsed <= FIXED_RANGE_TARGET_S, (
        f"fixed-inner range target ({FIXED_RANGE_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


@pytest.mark.bench
def test_bench_fixed_inner_worst_legal(inner_pool: ProcessPoolExecutor) -> None:
    # A small Fixed inner (inside ~37x27x17mm -> outside ~40x30x20mm
    # with 1mm clearance + 0.457mm SBS caliper on each side, the same
    # outside scale as `test_bench_casedesign.py`'s own worst-legal
    # product) holding a single tiny product, swept by
    # `WORST_LEGAL_COUNTS` case sizes at 6 orientations both levels --
    # the Phase 2 worst-legal case-level raw count (19,986 <= 20,000),
    # with the inner's outside box standing in for Phase 2's "product".
    raw_case_level = sum(ordered_factorizations_count(n) for n in WORST_LEGAL_COUNTS) * len(_UPRIGHT_HWL) * 2
    assert raw_case_level <= climits.MAX_RAW_CANDIDATES, (
        f"worst-legal fixture itself exceeds the Phase 2 cap: {raw_case_level:,}"
    )

    inner = _fixed_inner(inside_mm=(37.086, 27.086, 17.086), units=1)
    inputs = _request(
        product_dims_mm=(35.0, 25.0, 15.0), weight_kg=0.01, case_counts=WORST_LEGAL_COUNTS, inner=inner
    )
    pool_elapsed, result = _min_timing(inputs, executor=inner_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    _print_row(
        "fixed inner worst legal: 1-unit inner (~40x30x20), 60 case counts",
        pool_elapsed,
        FIXED_WORST_LEGAL_TARGET_S,
        serial_elapsed,
    )
    print(
        f"  raw_candidates={result.meta.raw_candidates} "
        f"distinct_candidates={result.meta.distinct_candidates} "
        f"solved={result.meta.solved} not_solved={result.meta.not_solved}"
    )
    assert pool_elapsed <= FIXED_WORST_LEGAL_TARGET_S, (
        f"fixed-inner worst-legal target ({FIXED_WORST_LEGAL_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


# --- Designed inner ----------------------------------------------------------


@pytest.mark.bench
def test_bench_designed_typical(inner_pool: ProcessPoolExecutor) -> None:
    # Criterion 8's own numbers: 6 per inner x 4 per case, upright
    # product -- 100x50x200mm, 0.5kg (matches R10's controller
    # measurement of 0.69s pooled for this exact case).
    inner = _designed_inner(units_per_inner=[6], upright=["H"])
    inputs = _request(
        product_dims_mm=(100.0, 50.0, 200.0),
        weight_kg=0.5,
        case_counts=[4],
        inner=inner,
        product_upright=["H"],
        case_upright=["H"],
    )
    pool_elapsed, _result = _min_timing(inputs, executor=inner_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    _print_row(
        "designed typical: 100x50x200 units_per_inner=[6] case=[4]",
        pool_elapsed,
        DESIGNED_TYPICAL_TARGET_S,
        serial_elapsed,
    )
    assert pool_elapsed <= DESIGNED_TYPICAL_TARGET_S, (
        f"designed typical target ({DESIGNED_TYPICAL_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


@pytest.mark.bench
def test_bench_designed_range(inner_pool: ProcessPoolExecutor) -> None:
    # units per inner 2-12, inners per case 2-12. Full upright on both
    # levels (HWL/HWL, O_p=O_i=6) makes `joint_raw = 191,844`, over
    # `MAX_JOINT_RAW = 30,000` (the request would 422) -- there is no
    # legal full-upright range request at this breadth, so this case
    # uses single-upright (H-only, O_p=O_i=2) on both levels, the
    # narrowest orientation set that keeps `joint_raw = 21,316 <=
    # 30,000` while covering the full 2-12 x 2-12 breadth criterion 8
    # asks for, as explicitly specified in §4.6 (not a deviation).
    inner = _designed_inner(units_per_inner=list(range(2, 13)), upright=["H"])
    inputs = _request(
        product_dims_mm=(100.0, 50.0, 200.0),
        weight_kg=0.5,
        case_counts=list(range(2, 13)),
        inner=inner,
        product_upright=["H"],
        case_upright=["H"],
    )
    pool_elapsed, _result = _min_timing(inputs, executor=inner_pool)
    serial_elapsed, _result = _min_timing(inputs, executor=None)
    _print_row(
        "designed range: 100x50x200 units_per_inner 2-12 case 2-12",
        pool_elapsed,
        DESIGNED_RANGE_TARGET_S,
        serial_elapsed,
    )
    assert pool_elapsed <= DESIGNED_RANGE_TARGET_S, (
        f"designed range target ({DESIGNED_RANGE_TARGET_S}s) missed: {pool_elapsed:.4f}s"
    )


# Three near-`MAX_JOINT_RAW` (<=30,000) combinations found by a closed-
# form search over `ilimits.joint_raw`'s formula (task I6 scratch
# probe, `~/.hermes/cache/scratch/`): single-valued `units_per_inner`
# and case `counts`, swept across full/partial upright mixes
# (`O_p, O_i` in {2, 4, 6} i.e. 1/2/3 allowed uprights each side) to
# satisfy the brief's "all-orientation and upright mixes" search. All
# three use the same small product (40x30x20mm-scale) as the fixed-
# inner worst-legal case above, so the worst-legal search stresses the
# §4.6 cap itself rather than the R10 small-product slow-solve effect.
_DESIGNED_WORST_LEGAL_CANDIDATES: list[tuple[str, list[str], int, int]] = [
    ("6x6 (HWL both)", _UPRIGHT_HWL, 4, 240),   # joint_raw = 29,160
    ("2x2 (H both)", ["H"], 48, 420),           # joint_raw = 29,160
    ("4x4 (HW both)", ["H", "W"], 8, 360),      # joint_raw = 28,800
]  # fmt: skip


@pytest.mark.bench
def test_bench_designed_worst_legal(inner_pool: ProcessPoolExecutor) -> None:
    # Search near MAX_JOINT_RAW over all-orientation/upright mixes
    # (see `_DESIGNED_WORST_LEGAL_CANDIDATES` above); keep the slowest
    # pooled time found and assert that against the target.
    rows: list[tuple[str, float, float]] = []
    slowest_label = None
    slowest_elapsed = -1.0
    for label, upright, units, count in _DESIGNED_WORST_LEGAL_CANDIDATES:
        inner = _designed_inner(units_per_inner=[units], upright=upright)
        inputs = _request(
            product_dims_mm=(40.0, 30.0, 20.0),
            weight_kg=0.05,
            case_counts=[count],
            inner=inner,
            product_upright=upright,
            case_upright=_UPRIGHT_HWL,
        )
        raw = ilimits.joint_raw(inputs)
        assert raw <= ilimits.MAX_JOINT_RAW, f"{label} fixture itself exceeds MAX_JOINT_RAW: {raw:,}"
        pool_elapsed, result = _min_timing(inputs, executor=inner_pool)
        serial_elapsed, _result = _min_timing(inputs, executor=None)
        rows.append((f"designed worst legal [{label}] joint_raw={raw:,}", pool_elapsed, serial_elapsed))
        print(
            f"  [{label}] joint_raw={raw:,} solved={result.meta.solved} not_solved={result.meta.not_solved}"
        )
        if pool_elapsed > slowest_elapsed:
            slowest_elapsed = pool_elapsed
            slowest_label = label

    print()
    print(f"{'case':<60}{'pool (s)':>10}{'target (s)':>12}{'serial (s, info)':>18}")
    for label, pool_elapsed, serial_elapsed in rows:
        mark = "OK" if pool_elapsed <= DESIGNED_WORST_LEGAL_TARGET_S else "MISS"
        print(
            f"{label:<60}{pool_elapsed:>10.4f}{DESIGNED_WORST_LEGAL_TARGET_S:>12.2f}"
            f"{serial_elapsed:>18.4f}  {mark}"
        )
    print(f"  slowest of {len(rows)} searched combos: [{slowest_label}] {slowest_elapsed:.4f}s")

    assert slowest_elapsed <= DESIGNED_WORST_LEGAL_TARGET_S, (
        f"designed worst-legal target ({DESIGNED_WORST_LEGAL_TARGET_S}s) missed by "
        f"[{slowest_label}]: {slowest_elapsed:.4f}s"
    )


# --- R10: small-product measurements; no product-size exemption -----------

# (label, product_dims_mm, weight_kg, units_per_inner, case_counts, upright)
_SMALL_PRODUCT_CASES: list[tuple[str, tuple[float, float, float], float, list[int], list[int], list[str]]] = [
    ("100x50x200 6x4 upright", (100.0, 50.0, 200.0), 0.5, [6], [4], ["H"]),
    ("60x40x20 6x4 upright", (60.0, 40.0, 20.0), 0.2, [6], [4], ["H"]),
    ("30x20x10 6x4 upright", (30.0, 20.0, 10.0), 0.01, [6], [4], ["H"]),
    ("30x20x10 all uprights [2,4]x[2,4]", (30.0, 20.0, 10.0), 0.01, [2, 4], [2, 4], _UPRIGHT_HWL),
]  # fmt: skip


@pytest.mark.bench
@pytest.mark.parametrize("label,dims,weight,units_per_inner,case_counts,upright", _SMALL_PRODUCT_CASES)
def test_bench_small_product_measurement(
    inner_pool: ProcessPoolExecutor, label, dims, weight, units_per_inner, case_counts, upright
) -> None:
    inner = _designed_inner(units_per_inner=units_per_inner, upright=upright)
    inputs = _request(
        product_dims_mm=dims,
        weight_kg=weight,
        case_counts=case_counts,
        inner=inner,
        product_upright=upright,
        case_upright=upright,
    )
    elapsed, result = _min_timing(inputs, executor=inner_pool)
    # R11: these are regression ceilings for the R10 tiny-product stress
    # measurement, not the spec's Designed typical/range speed targets.
    ceiling = SMALL_PRODUCT_TYPICAL_CEILING_S if units_per_inner == [6] else SMALL_PRODUCT_RANGE_CEILING_S
    print(
        f"\n{label}: min_of_3={elapsed:.4f}s ceiling={ceiling:.1f}s "
        f"raw={result.meta.raw_candidates} distinct={result.meta.distinct_candidates} "
        f"solved={result.meta.solved} not_solved={result.meta.not_solved} "
        f"pool_degraded={result.meta.pool_degraded} timings_ms={result.meta.timings_ms}"
    )
    print(f"  top10 candidate_key (by rank): {[c.candidate_key for c in result.candidates[:10]]}")
    assert not result.meta.pool_degraded
    assert elapsed <= ceiling, f"{label}: {elapsed:.4f}s exceeds the R11 regression ceiling {ceiling:.1f}s"
