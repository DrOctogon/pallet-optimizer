"""Oracle equality suite (task-11-brief.md step 1): for every fixture
instance (solver/tests/fixtures/oracle_instances.json, task 9's independent
CP-SAT oracle), the heuristic-only phase must never exceed the proven
optimum and the full (exact) phase must match it exactly.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from conftest import c2  # noqa: E402
from palletopt_solver import solve  # noqa: E402

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "oracle_instances.json"

with FIXTURE_PATH.open() as f:
    _INSTANCES = json.load(f)["instances"]

_IDS = [f"{inst['L']}x{inst['W']}_{inst['a']}x{inst['b']}" for inst in _INSTANCES]


@pytest.mark.parametrize("instance", _INSTANCES, ids=_IDS)
def test_heuristic_phase_never_exceeds_optimum(instance):
    L, W, a, b, optimum = instance["L"], instance["W"], instance["a"], instance["b"], instance["optimum"]
    result = solve(c2(L, W, a, b), exact_phase=False)
    assert result.solutions[0].cases_per_layer <= optimum


@pytest.mark.parametrize("instance", _INSTANCES, ids=_IDS)
def test_exact_phase_matches_optimum(instance):
    L, W, a, b, optimum = instance["L"], instance["W"], instance["a"], instance["b"], instance["optimum"]
    result = solve(c2(L, W, a, b))
    assert result.solutions[0].cases_per_layer == optimum
