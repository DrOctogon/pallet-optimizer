"""I6 proposal 2: exact-round pool dispatch preserves the entire working set."""

import copy
from concurrent.futures import ProcessPoolExecutor
from itertools import islice
from multiprocessing import get_context

import pytest
from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign import sweep
from palletopt_solver.casedesign.models import CaseDesignInputs


def _working(count):
    inputs = CaseDesignInputs.model_validate(
        {
            "schema_version": 2,
            "mode": "case_design",
            "product": {
                "length_mm": 100,
                "width_mm": 70,
                "height_mm": 60,
                "weight_kg": 0.2,
                "allowed_upright": ["H"],
            },
            "case": {
                "style": "rsc",
                "board": {"key": "c", "name": "C", "caliper_mm": 4, "grammage_gsm": 481.6},
                "allowed_upright": ["H"],
            },
            "sizing": {"kind": "search", "counts": [1, 2, 3, 4, 6]},
            "pallet": {"name": "Small", "length_mm": 600, "width_mm": 400, "height_mm": 100, "weight_kg": 10},
            "constraints": {"max_load_height_mm": 600, "max_gross_weight_kg": 1000},
        }
    )
    stage = sweep.case_stage(
        sweep.product_like(inputs.product),
        (0, 0, 0),
        inputs.case,
        inputs.sizing,
        inputs.limits,
        [],
        inputs.pallet,
        inputs.constraints,
    )
    solve_set, _, _ = sweep.select_solve_set(stage.survivors, inputs.pallet, inputs.constraints)
    results, _ = sweep.solve_all(
        [(key, cand.pallet_inputs) for key, cand in solve_set], exact=False, executor=None
    )
    working = {}
    for key, cand in solve_set:
        sweep.apply_solve_result(cand, results[key])
        if cand.pallet_summary is not None:
            working[key] = cand
        if len(working) == count:
            break
    assert len(working) == count
    # Force the +1 candidate into round two: first-round exact solves replace
    # these provisional scores with real scores, leaving the unsolved key on top.
    for index, cand in enumerate(working.values()):
        cand.units_per_pallet = 1_000_000 if index < climits.EXACT_TOP_K else 999_999
    return working


class _RecordingExecutor:
    def __init__(self, pool):
        self.pool = pool
        self.batches = []

    def map(self, fn, *iterables):
        payloads = list(iterables[0])
        materialized = [payloads, *(list(islice(values, len(payloads))) for values in iterables[1:])]
        self.batches.append(len(materialized[0]))
        return self.pool.map(fn, *materialized)


@pytest.mark.parametrize("count", [climits.EXACT_TOP_K, climits.EXACT_TOP_K + 1])
def test_exact_round_working_dict_identical_serial_vs_spawn_pool(count, monkeypatch):
    serial = _working(count)
    pooled = copy.deepcopy(serial)
    rounds = []
    original = sweep.solve_all

    def record(jobs, **kwargs):
        rounds.append(len(jobs))
        return original(jobs, **kwargs)

    monkeypatch.setattr(sweep, "solve_all", record)
    sweep.run_exact_phase(serial)
    expected_rounds = [climits.EXACT_TOP_K] + ([1] if count > climits.EXACT_TOP_K else [])
    assert rounds == expected_rounds
    rounds.clear()
    with ProcessPoolExecutor(2, mp_context=get_context("spawn")) as pool:
        executor = _RecordingExecutor(pool)
        sweep.run_exact_phase(pooled, executor=executor)
    assert rounds == expected_rounds
    assert executor.batches == [climits.EXACT_TOP_K]
    assert pooled == serial
