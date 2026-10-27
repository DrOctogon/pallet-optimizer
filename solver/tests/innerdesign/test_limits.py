"""Tests for `innerdesign.limits` (task I1): the §4.6 joint cap's pure
combinatorics (`joint_raw`) and its enforcement through
`CaseDesignInputsV3`'s cross-field validator (loc `["inner", "sizing"]`
for the Designed path, `["sizing"]` for the Fixed-inner Phase 2 cap with
`O_i` swapped in).
"""

import copy

import pytest
from palletopt_solver.casedesign.limits import MAX_COUNT, MAX_COUNTS, MAX_RAW_CANDIDATES
from palletopt_solver.casedesign.limits import ordered_factorizations_count as F
from palletopt_solver.innerdesign import limits as ilimits
from palletopt_solver.innerdesign.limits import MAX_JOINT_RAW, MAX_UNITS_LIST, MAX_UNITS_PER_INNER, joint_raw
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from pydantic import ValidationError


def v3_ok() -> dict:
    """A minimal, field-valid v3 request with a Designed inner (same shape
    as `test_models.py`'s fixture, duplicated per this repo's test
    convention -- see `casedesign/test_limits.py`'s `valid_request()`)."""
    return {
        "schema_version": 3,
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
        "inner": {
            "style": "rte",
            "board": {
                "key": "sbs-18",
                "name": "SBS 18 pt",
                "caliper_mm": 0.457,
                "grammage_gsm": 396.0,
                "derived": False,
            },
            "blank": {"glue_mm": 15.0, "tuck_mm": 15.0},
            "clearance_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
            "allowed_upright": ["H", "W", "L"],
            "sizing": {"kind": "designed", "units_per_inner": [6]},
        },
    }


def test_constants():
    assert MAX_JOINT_RAW == 30_000
    assert MAX_UNITS_PER_INNER == 200
    assert MAX_UNITS_LIST == 30


def _set(data: dict, path: str, value) -> dict:
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value
    return data


def test_joint_raw_units_2_12_inners_2_12_upright_only():
    # §4.6 worked example: units 2-12 x inners 2-12, product ["H"], inner
    # ["H"] -> 146 x 146 = 21,316 (legal, measured 1.4 s).
    data = _set(v3_ok(), "sizing", {"kind": "search", "counts": list(range(2, 13))})
    data = _set(data, "product.allowed_upright", ["H"])
    data = _set(data, "inner.allowed_upright", ["H"])
    data = _set(data, "inner.sizing", {"kind": "designed", "units_per_inner": list(range(2, 13))})
    inputs = CaseDesignInputsV3.model_validate(data)
    assert joint_raw(inputs) == 21_316


def test_joint_raw_units_2_8_inners_2_8_all_orientations_over_cap():
    # §4.6 worked example: units 2-8 x inners 2-8, all orientations ->
    # 222 x 222 = 49,284 (rejected, measured 4.0 s).
    data = _set(v3_ok(), "sizing", {"kind": "search", "counts": list(range(2, 9))})
    data = _set(data, "product.allowed_upright", ["H", "W", "L"])
    data = _set(data, "case.allowed_upright", ["H", "W", "L"])
    data = _set(data, "inner.allowed_upright", ["H", "W", "L"])
    data = _set(data, "inner.sizing", {"kind": "designed", "units_per_inner": list(range(2, 9))})
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(data)
    errors = exc_info.value.errors()
    matching = [err for err in errors if tuple(err["loc"]) == ("inner", "sizing")]
    assert matching
    message = str(matching[0]["ctx"]["error"])
    assert "49,284" in message
    assert "30,000" in message


def test_joint_raw_exactly_at_cap_passes(monkeypatch):
    data = _set(v3_ok(), "sizing", {"kind": "search", "counts": [12]})
    data = _set(data, "product.allowed_upright", ["H"])
    data = _set(data, "inner.allowed_upright", ["H"])
    data = _set(data, "inner.sizing", {"kind": "designed", "units_per_inner": [12]})
    # units=[12], inners=[12], O_p=O_i=2: F(12) = 18, so joint_raw =
    # (18*2) * (18*2) = 36*36 = 1,296.
    monkeypatch.setattr(ilimits, "MAX_JOINT_RAW", 1_296)
    CaseDesignInputsV3.model_validate(data)  # must not raise: exactly at the cap

    monkeypatch.setattr(ilimits, "MAX_JOINT_RAW", 1_295)
    with pytest.raises(ValidationError):
        CaseDesignInputsV3.model_validate(data)


def test_fixed_inner_raw_count_uses_o_i_not_o_p():
    # Same "top 60 most-composite counts <= 500" trick as
    # casedesign/test_limits.py's cap-busting test, but with a Fixed
    # inner (one allowed upright pair -> O_i = 4) instead of the
    # product's own orientations, so the raw count is 5,113 * 4 =
    # 20,452, over the Phase 2 cap of 20,000.
    counts = sorted(range(1, MAX_COUNT + 1), key=F, reverse=True)[:MAX_COUNTS]
    raw_sum = sum(F(n) for n in counts)
    assert raw_sum == 5_113  # pins the shared worked figure
    total = raw_sum * 4
    assert total == 20_452

    data = _set(v3_ok(), "sizing", {"kind": "search", "counts": counts})
    data = _set(data, "product.allowed_upright", ["H", "W", "L"])  # irrelevant: O_i replaces O_p here
    data = _set(
        data,
        "inner.sizing",
        {
            "kind": "fixed",
            "basis": "inside",
            "dims_mm": {"length": 100, "width": 100, "height": 100},
            "units": 6,
        },
    )
    data = _set(data, "inner.allowed_upright", ["H", "W"])  # O_i = 2 * 2 = 4
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(data)
    errors = exc_info.value.errors()
    matching = [err for err in errors if tuple(err["loc"]) == ("sizing",)]
    assert matching
    message = str(matching[0]["ctx"]["error"])
    assert f"{total:,}" in message
    assert f"{MAX_RAW_CANDIDATES:,}" in message


def test_fixed_inner_raw_count_within_cap_passes():
    data = _set(v3_ok(), "sizing", {"kind": "search", "counts": [12]})
    data = _set(
        data,
        "inner.sizing",
        {
            "kind": "fixed",
            "basis": "inside",
            "dims_mm": {"length": 100, "width": 100, "height": 100},
            "units": 6,
        },
    )
    data = _set(data, "inner.allowed_upright", ["H"])
    CaseDesignInputsV3.model_validate(data)  # must not raise
