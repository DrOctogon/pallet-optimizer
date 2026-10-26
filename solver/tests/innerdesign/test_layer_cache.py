"""Request-scoped, process-safe I6 layer-cache correctness evidence."""

import hashlib
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from multiprocessing import get_context

import pytest
from palletopt_solver import Inputs, pipeline
from palletopt_solver.casedesign import sweep
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.geometry import Layout
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from palletopt_solver.innerdesign.sweep import design_cases_v3

from .perf_fixtures import small_product_request


def _bytes(result):
    return result.model_dump_json(exclude={"meta": {"timings_ms"}})


def _pallet_request():
    return Inputs.model_validate(
        {
            "schema_version": 1,
            "mode": "single_sku_case",
            "case": {
                "length_mm": 100,
                "width_mm": 70,
                "height_mm": 60,
                "weight_kg": 0.2,
                "allowed_upright": ["H", "W", "L"],
            },
            "pallet": {"name": "Small", "length_mm": 600, "width_mm": 400, "height_mm": 100, "weight_kg": 10},
            "constraints": {"max_load_height_mm": 600, "max_gross_weight_kg": 1000},
        }
    )


@pytest.mark.parametrize("budget", [0, 1, pipeline.BUDGET_CELLS])
def test_cached_layer_search_preserves_bytes_and_budget(budget, monkeypatch):
    request = _pallet_request()
    cache = {}
    calls = []
    original = pipeline._base_layer_search

    def record(*args):
        calls.append(args)
        return original(*args)

    monkeypatch.setattr(pipeline, "_base_layer_search", record)
    pipeline.solve(request, exact_phase=False, budget_cells=budget, _layer_cache=cache)
    initial_calls = len(calls)
    assert initial_calls == 3
    cached = pipeline.solve(request, exact_phase=True, budget_cells=budget, _layer_cache=cache)
    assert len(calls) == initial_calls
    uncached = pipeline.solve(request, exact_phase=True, budget_cells=budget)
    assert _bytes(cached) == _bytes(uncached)
    assert all(key[-1] == budget // 3 for key in cache)
    different_budget = budget + 6
    pipeline.solve(request, exact_phase=False, budget_cells=different_budget, _layer_cache=cache)
    assert {key[-1] for key in cache} == {budget // 3, different_budget // 3}


def test_worker_cache_survives_a_different_spawn_pool():
    jobs = [(str(index), _pallet_request()) for index in range(sweep._POOL_MIN_JOBS + 1)]
    caches = {}
    with ProcessPoolExecutor(2, mp_context=get_context("spawn")) as first_pool:
        sweep.solve_all(jobs, exact=False, executor=first_pool, layer_caches=caches)
    assert len(caches) == len(jobs)
    assert all(len(cache) == 3 for cache in caches.values())
    with ProcessPoolExecutor(2, mp_context=get_context("spawn")) as second_pool:
        cached, degraded = sweep.solve_all(jobs, exact=True, executor=second_pool, layer_caches=caches)
    uncached, _ = sweep.solve_all(jobs, exact=True, executor=None)
    assert not degraded
    assert {key: _bytes(result) for key, result in cached.items()} == {
        key: _bytes(result) for key, result in uncached.items()
    }


def _assert_design_bytes_equal(inputs, monkeypatch, executor):
    cached = design_cases_v3(inputs, executor=executor)
    original = sweep.solve_all

    def without_cache(jobs, **kwargs):
        kwargs.pop("layer_caches", None)
        return original(jobs, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(sweep, "solve_all", without_cache)
        patch.setattr("palletopt_solver.innerdesign.sweep.solve_all", without_cache)
        uncached = design_cases_v3(inputs, executor=executor)
    assert _bytes(cached) == _bytes(uncached)
    return cached


@pytest.mark.parametrize(
    "all_uprights,pre_cache_sha256",
    [
        (False, "73991b944d4ac2acaacc0e09e61aff81659c0be11989fdabe9777fb07027d825"),
        (True, "17f76b3bca766a3d332e02cfaf1b69a9b28190cd3bb5d7d5070d04a35cfab081"),
    ],
    ids=["H-only", "all-orientation"],
)
def test_full_failing_fixtures_cache_bytes_equal_uncached(all_uprights, pre_cache_sha256, monkeypatch):
    # Intentionally full-size: these two slow regression oracles are explicitly
    # required by I6, not reduced pallets or weakened solve/exact budgets.
    # Digests were captured before editing pipeline.py; exclude only timings.
    inputs = CaseDesignInputsV3.model_validate(small_product_request(all_uprights))
    with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as pool:
        result = _assert_design_bytes_equal(inputs, monkeypatch, pool)
    assert hashlib.sha256(_bytes(result).encode()).hexdigest() == pre_cache_sha256


@pytest.mark.parametrize("version", [2, 3])
def test_request_cache_does_not_leak_to_next_design(version, monkeypatch):
    data = small_product_request()
    data["product"].update(length_mm=100, width_mm=70, height_mm=60)
    data["pallet"].update(length_mm=600, width_mm=400)
    if version == 2:
        data.pop("inner")
        data["schema_version"] = 2
        inputs = CaseDesignInputs.model_validate(data)
        design = sweep.design_cases
    else:
        inputs = CaseDesignInputsV3.model_validate(data)
        design = design_cases_v3
    original = sweep.solve_all
    request_caches = []

    def record(jobs, **kwargs):
        if not kwargs["exact"]:
            assert kwargs["layer_caches"] == {}
            request_caches.append(kwargs["layer_caches"])
        return original(jobs, **kwargs)

    monkeypatch.setattr(sweep, "solve_all", record)
    monkeypatch.setattr("palletopt_solver.innerdesign.sweep.solve_all", record)
    first = design(inputs)
    second = design(inputs)
    assert len(request_caches) == 2
    assert request_caches[0] is not request_caches[1]
    assert _bytes(first) == _bytes(second)


def test_stale_cached_layout_is_detected_by_byte_oracle(monkeypatch):
    data = small_product_request()
    data["product"].update(length_mm=100, width_mm=70, height_mm=60)
    data["pallet"].update(length_mm=600, width_mm=400)
    inputs = CaseDesignInputsV3.model_validate(data)
    original = pipeline._get_base_layer_search
    sabotaged = []

    def stale(Lc, Wc, a, b, share, cache):
        base = original(Lc, Wc, a, b, share, cache)
        if cache and not sabotaged:
            sabotaged.append((Lc, Wc, a, b, share))
            return replace(base, layouts=(Layout("column", ((0, 0, a, b),)),), optimized=None)
        return base

    monkeypatch.setattr(pipeline, "_get_base_layer_search", stale)
    with pytest.raises(AssertionError):
        _assert_design_bytes_equal(inputs, monkeypatch, None)
    assert len(sabotaged) == 1
