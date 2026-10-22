"""Acceptance tests for `solve()` (task-10-brief.md Step 1): the §1
criterion-1/3a worked examples and the criterion-2 oracle parametrization
(shared with T11 via `conftest.c2`).
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from conftest import c2, make_inputs  # noqa: E402
from palletopt_solver import solve  # noqa: E402


def test_criterion1():
    r = solve(make_inputs())
    top = r.solutions[0]
    assert (top.cases_per_layer, top.layers, top.cases_per_pallet) == (10, 5, 50)
    assert top.family == "two_block" and top.stack_mode == "column" and top.proven_optimal
    assert top.limiting_factor == "height"
    assert top.load_height_mm == 1422.4
    assert abs(top.gross_weight_kg / 0.45359237 - 1148) < 0.01


def test_criterion3a_interlock():
    s = next(s for s in solve(make_inputs()).solutions if s.solution_key == "H|two_block|interlock")
    assert s.cases_per_pallet == 50 and s.layer_b is not None and s.layer_b != s.layer_a
    assert s.bridging_ratio > 0
    assert s.layer_sequence == ["A", "B", "A", "B", "A"]


@pytest.mark.parametrize(
    "L,W,a,b,v",
    [(41, 41, 13, 7, 18), (45, 34, 12, 3, 41), (41, 31, 13, 3, 32), (42, 26, 9, 4, 30)],
)
def test_criterion2(L, W, a, b, v):  # mm; pallet = container, height/weight non-binding
    r = solve(c2(L, W, a, b))
    assert r.solutions[0].cases_per_layer == v and r.solutions[0].proven_optimal
