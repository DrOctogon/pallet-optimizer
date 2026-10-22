"""Tests for `casedesign.limits` (task P1): the pure `ordered_factorizations_count`
combinatorics, `raw_candidate_count`, and the request-size cap enforced by
`CaseDesignInputs`' cross-field validator (loc `["sizing"]`).
"""

import copy

import pytest
from palletopt_solver.casedesign import limits as climits
from palletopt_solver.casedesign.limits import (
    EXACT_ROUNDS,
    EXACT_TOP_K,
    EXCLUDED_LIST_MAX,
    MAX_COUNT,
    MAX_COUNTS,
    MAX_LIBRARY,
    MAX_PALLET_SOLVES,
    MAX_RAW_CANDIDATES,
    ordered_factorizations_count,
    raw_candidate_count,
)
from palletopt_solver.casedesign.models import CaseDesignInputs
from pydantic import ValidationError


def valid_request() -> dict:
    """A minimal, field-valid `CaseDesignInputs` request (not tied to any
    physical fit — P1 only validates wire shape and request-size limits)."""
    return {
        "schema_version": 2,
        "mode": "case_design",
        "product": {
            "name": "widget",
            "length_mm": 100.0,
            "width_mm": 50.0,
            "height_mm": 200.0,
            "weight_kg": 0.5,
            "allowed_upright": ["H"],
        },
        "clearance": {"length_mm": 0.0, "width_mm": 0.0, "height_mm": 0.0},
        "case": {
            "style": "rsc",
            "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
            "allowances": None,
            "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
            "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
            "rounding_mm": 1.0,
            "allowed_upright": ["H"],
        },
        "sizing": {"kind": "search", "counts": [12]},
        "limits": {
            "max_inside_mm": {"length": None, "width": None, "height": None},
            "max_case_gross_kg": None,
            "warn_case_gross_kg": 23.0,
            "max_aspect_ratio": None,
        },
        "library_cases": [],
        "pallet": {
            "name": "GMA 48×40 in",
            "length_mm": 1219.2,
            "width_mm": 1016.0,
            "height_mm": 152.4,
            "weight_kg": 21.8,
        },
        "constraints": {
            "max_load_height_mm": 1524.0,
            "max_gross_weight_kg": 997.9032,
            "max_overhang_mm": {"length": 0.0, "width": 0.0},
            "max_underhang_mm": {"length": None, "width": None},
            "max_layers": None,
        },
    }


def _set(data: dict, path: str, value) -> dict:
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value
    return data


def test_constants():
    assert MAX_RAW_CANDIDATES == 20_000
    assert MAX_PALLET_SOLVES == 200
    assert EXACT_TOP_K == 10
    assert EXACT_ROUNDS == 3
    assert EXCLUDED_LIST_MAX == 50
    assert MAX_COUNTS == 60
    assert MAX_COUNT == 500
    assert MAX_LIBRARY == 200


@pytest.mark.parametrize(
    "n,expected",
    [(12, 18), (480, 189), (360, 180), (1, 1), (7, 3)],
)
def test_ordered_factorizations_count(n, expected):
    assert ordered_factorizations_count(n) == expected


def test_raw_candidate_count_search_single_upright():
    data = _set(valid_request(), "sizing", {"kind": "search", "counts": [12]})
    data = _set(data, "product.allowed_upright", ["H"])
    inputs = CaseDesignInputs.model_validate(data)
    assert raw_candidate_count(inputs) == 36


def test_raw_candidate_count_search_all_uprights():
    data = _set(valid_request(), "sizing", {"kind": "search", "counts": [12]})
    data = _set(data, "product.allowed_upright", ["H", "W", "L"])
    inputs = CaseDesignInputs.model_validate(data)
    assert raw_candidate_count(inputs) == 108


def test_search_over_cap_is_rejected_with_sizing_loc():
    # The spec's own worked example (§4.4): the 60 most composite counts
    # <= 500, all 3 uprights, is 30,678 raw candidates, over the 20,000 cap.
    counts = sorted(range(1, MAX_COUNT + 1), key=ordered_factorizations_count, reverse=True)[:MAX_COUNTS]
    total = sum(ordered_factorizations_count(n) for n in counts) * 6
    assert total == 30_678  # pins the spec's worked figure

    data = _set(valid_request(), "sizing", {"kind": "search", "counts": counts})
    data = _set(data, "product.allowed_upright", ["H", "W", "L"])
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputs.model_validate(data)
    errors = exc_info.value.errors()
    assert any(tuple(err["loc"]) == ("sizing",) for err in errors)
    message = str(next(err for err in errors if tuple(err["loc"]) == ("sizing",))["ctx"]["error"])
    assert f"{total:,}" in message


def test_search_exactly_at_cap_passes(monkeypatch):
    data = _set(valid_request(), "sizing", {"kind": "search", "counts": [12]})
    data = _set(data, "product.allowed_upright", ["H", "W", "L"])
    # raw count for counts=[12], all uprights, is 108 (pinned above).
    monkeypatch.setattr(climits, "MAX_RAW_CANDIDATES", 108)
    CaseDesignInputs.model_validate(data)  # must not raise: exactly at the cap

    monkeypatch.setattr(climits, "MAX_RAW_CANDIDATES", 107)
    with pytest.raises(ValidationError):
        CaseDesignInputs.model_validate(data)
