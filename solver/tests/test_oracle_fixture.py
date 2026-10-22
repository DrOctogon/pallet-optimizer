"""Validates the committed independent CP-SAT oracle fixture.

This test is deliberately cheap: it only loads and checks the committed
JSON produced by ``solver/tests/oracle/build_fixture.py``. It must never
invoke CP-SAT itself.
"""

import json
from pathlib import Path

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "oracle_instances.json"

PINNED = {
    (42, 26, 9, 4): 30,
    (41, 41, 13, 7): 18,
    (45, 34, 12, 3): 41,
    (41, 31, 13, 3): 32,
    (13, 8, 4, 4): 6,
}


def _load():
    with FIXTURE_PATH.open() as f:
        return json.load(f)


def test_fixture_file_loads():
    data = _load()
    assert isinstance(data, dict)
    assert "instances" in data
    assert isinstance(data["instances"], list)


def test_fixture_has_at_least_65_instances():
    data = _load()
    assert len(data["instances"]) >= 65


def test_pinned_instances_present_with_expected_optima():
    data = _load()
    by_key = {
        (inst["L"], inst["W"], inst["a"], inst["b"]): inst["optimum"]
        for inst in data["instances"]
    }
    for key, expected_optimum in PINNED.items():
        assert key in by_key, f"pinned instance {key} missing from fixture"
        assert by_key[key] == expected_optimum, (
            f"pinned instance {key} optimum {by_key[key]} != expected {expected_optimum}"
        )


def test_every_optimum_is_at_most_the_area_upper_bound():
    data = _load()
    for inst in data["instances"]:
        L, W, a, b = inst["L"], inst["W"], inst["a"], inst["b"]
        ub = (L * W) // (a * b)
        assert inst["optimum"] <= ub, f"instance {(L, W, a, b)} optimum {inst['optimum']} exceeds UB {ub}"


def test_no_duplicate_instances():
    data = _load()
    keys = [(inst["L"], inst["W"], inst["a"], inst["b"]) for inst in data["instances"]]
    assert len(keys) == len(set(keys)), "duplicate (L, W, a, b) tuples found in fixture"


def test_all_instances_have_a_gte_b():
    data = _load()
    for inst in data["instances"]:
        assert inst["a"] >= inst["b"], f"instance {inst} has a < b"
