"""Tests for `innerdesign.models` (task I1): Wire Format v3 parsing, §4.6
boundaries, and the `CaseDesignInputsV3` cross-field rules (v2 rules
passthrough, the Designed-inner "needs case Search sizing" rule, and the
§4.6 joint/Fixed caps -- integration coverage lives in `test_limits.py`).
"""

import copy

import pytest
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.innerdesign.models import CaseDesignInputsV3
from pydantic import ValidationError


def v2_ok() -> dict:
    """The Wire Format v2 request, verbatim from `casedesign/test_models.py`."""
    return {
        "schema_version": 2,
        "mode": "case_design",
        "product": {
            "name": "",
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


def inner_ok() -> dict:
    """The Wire Formats `inner` example (global-constraints.md), Designed
    sizing."""
    return {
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
    }


def v3_ok() -> dict:
    """The v3 request: the v2 request + `inner` (Designed), `schema_version: 3`."""
    return v2_ok() | {"schema_version": 3, "inner": inner_ok()}


def v3_no_inner() -> dict:
    return v2_ok() | {"schema_version": 3, "inner": None}


def _set_path(data: dict, path: str, value) -> dict:
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value
    return data


def _locs(exc: ValidationError) -> list[tuple]:
    locs = []
    for err in exc.errors():
        loc = err["loc"]
        while loc and isinstance(loc[-1], int):
            loc = loc[:-1]
        locs.append(tuple(loc))
    return locs


def test_v3_request_with_inner_parses():
    inputs = CaseDesignInputsV3.model_validate(v3_ok())
    assert inputs.schema_version == 3
    assert inputs.inner is not None
    assert inputs.inner.style == "rte"
    assert inputs.inner.board.key == "sbs-18"
    assert inputs.inner.sizing.kind == "designed"
    assert inputs.inner.sizing.units_per_inner == [6]


def test_inner_null_parses_and_as_v2_equals_v2_contract_request():
    inputs = CaseDesignInputsV3.model_validate(v3_no_inner())
    assert inputs.inner is None
    v2_model = CaseDesignInputs.model_validate(v2_ok())
    assert inputs.as_v2() == v2_model


def test_as_v2_round_trips_field_values():
    inputs = CaseDesignInputsV3.model_validate(v3_no_inner())
    dumped = inputs.as_v2().model_dump(mode="json")
    assert dumped == v2_ok()


@pytest.mark.parametrize(
    "path,value,expected_loc",
    [
        ("inner.sizing.units_per_inner", [0], ("inner", "sizing", "designed", "units_per_inner")),
        ("inner.sizing.units_per_inner", [201], ("inner", "sizing", "designed", "units_per_inner")),
        (
            "inner.sizing.units_per_inner",
            list(range(1, 32)),
            ("inner", "sizing", "designed", "units_per_inner"),
        ),
        ("inner.board.caliper_mm", 0.09, ("inner", "board", "caliper_mm")),
        ("inner.board.caliper_mm", 3.01, ("inner", "board", "caliper_mm")),
        ("inner.board.grammage_gsm", 49, ("inner", "board", "grammage_gsm")),
        ("inner.board.grammage_gsm", 2001, ("inner", "board", "grammage_gsm")),
        ("inner.clearance_mm.length", 100.1, ("inner", "clearance_mm", "length")),
        ("inner.blank.glue_mm", 100.1, ("inner", "blank", "glue_mm")),
        ("inner.blank.tuck_mm", 100.1, ("inner", "blank", "tuck_mm")),
    ],
)
def test_field_bound_violations(path, value, expected_loc):
    bad = _set_path(v3_ok(), path, value)
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(bad)
    assert expected_loc in _locs(exc_info.value)


def test_fixed_inner_dims_below_bound_rejected():
    data = copy.deepcopy(v3_ok())
    data["inner"]["sizing"] = {
        "kind": "fixed",
        "basis": "inside",
        "dims_mm": {"length": 0.9, "width": 100, "height": 100},
        "units": 6,
    }
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(data)
    assert ("inner", "sizing", "fixed", "dims_mm", "length") in _locs(exc_info.value)


@pytest.mark.parametrize("length", [1, 5000])
def test_fixed_inner_dims_bound_accepted(length):
    data = copy.deepcopy(v3_ok())
    data["inner"]["sizing"] = {
        "kind": "fixed",
        "basis": "inside",
        "dims_mm": {"length": length, "width": 100, "height": 100},
        "units": 6,
    }
    CaseDesignInputsV3.model_validate(data)  # must not raise


def test_fixed_inner_dims_above_bound_rejected():
    data = copy.deepcopy(v3_ok())
    data["inner"]["sizing"] = {
        "kind": "fixed",
        "basis": "inside",
        "dims_mm": {"length": 5000.1, "width": 100, "height": 100},
        "units": 6,
    }
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(data)
    assert ("inner", "sizing", "fixed", "dims_mm", "length") in _locs(exc_info.value)


@pytest.mark.parametrize("units", [0, 201])
def test_fixed_inner_units_bound_violation(units):
    data = copy.deepcopy(v3_ok())
    data["inner"]["sizing"] = {
        "kind": "fixed",
        "basis": "inside",
        "dims_mm": {"length": 100, "width": 100, "height": 100},
        "units": units,
    }
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(data)
    assert ("inner", "sizing", "fixed", "units") in _locs(exc_info.value)


def test_allowed_upright_duplicate_rejected():
    bad = _set_path(v3_ok(), "inner.allowed_upright", ["H", "H"])
    with pytest.raises(ValidationError):
        CaseDesignInputsV3.model_validate(bad)


def test_allowed_upright_empty_rejected():
    bad = _set_path(v3_ok(), "inner.allowed_upright", [])
    with pytest.raises(ValidationError):
        CaseDesignInputsV3.model_validate(bad)


def test_designed_inner_with_fixed_case_sizing_rejected():
    bad = _set_path(
        v3_ok(),
        "sizing",
        {"kind": "fixed", "basis": "inside", "dims_mm": {"length": 400.0, "width": 150.0, "height": 200.0}},
    )
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(bad)
    assert ("inner", "sizing") in _locs(exc_info.value)
    message = str(
        next(err for err in exc_info.value.errors() if tuple(err["loc"]) == ("inner", "sizing"))["ctx"][
            "error"
        ]
    )
    assert message == "A designed inner carton needs case Search sizing."


def test_designed_inner_with_search_case_sizing_accepted():
    CaseDesignInputsV3.model_validate(v3_ok())  # must not raise


def test_designed_inner_with_library_case_sizing_rejected():
    lib_case = {
        "id": "case-1",
        "name": "My case",
        "basis": "inside",
        "dims_mm": {"length": 400.0, "width": 150.0, "height": 200.0},
        "style": "rsc",
        "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
        "allowances": None,
        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
        "rounding_mm": 1.0,
    }
    bad = _set_path(v3_ok(), "sizing", {"kind": "library", "case_ids": ["case-1"]})
    bad = _set_path(bad, "library_cases", [lib_case])
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(bad)
    assert ("inner", "sizing") in _locs(exc_info.value)


def _lib_case(case_id: str) -> dict:
    return {
        "id": case_id,
        "name": "My case",
        "basis": "inside",
        "dims_mm": {"length": 400.0, "width": 150.0, "height": 200.0},
        "style": "rsc",
        "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
        "allowances": None,
        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
        "rounding_mm": 1.0,
    }


def _fixed_inner_with_library_case_sizing(case_ids: list[str], library_cases: list[dict]) -> dict:
    """A Fixed inner (so step 4's cap path runs, not step 2's Designed-inner
    rule) paired with case library sizing, to isolate the library-ids-match
    rule re-check (v2's rule, independent of the sizing swap) from the
    unrelated Designed-inner-needs-Search-sizing rule."""
    data = copy.deepcopy(v3_ok())
    data["inner"]["sizing"] = {
        "kind": "fixed",
        "basis": "inside",
        "dims_mm": {"length": 100, "width": 100, "height": 100},
        "units": 6,
    }
    data = _set_path(data, "sizing", {"kind": "library", "case_ids": case_ids})
    data = _set_path(data, "library_cases", library_cases)
    return data


def test_fixed_inner_with_library_sizing_matching_library_cases_accepted():
    data = _fixed_inner_with_library_case_sizing(["case-1"], [_lib_case("case-1")])
    CaseDesignInputsV3.model_validate(data)  # must not raise


def test_fixed_inner_with_library_sizing_mismatched_library_cases_rejected():
    # library_cases is empty but sizing.case_ids names a case: the swap at
    # step 1 would otherwise mask this (R4 fix: re-checked against the real
    # sizing/library_cases, independent of the swap).
    data = _fixed_inner_with_library_case_sizing(["case-1"], [])
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(data)
    assert ("library_cases",) in _locs(exc_info.value)
    message = str(
        next(err for err in exc_info.value.errors() if tuple(err["loc"]) == ("library_cases",))["ctx"][
            "error"
        ]
    )
    assert message == "library_cases ids must match sizing.case_ids exactly, in order"


def test_max_load_height_must_exceed_pallet_height_on_v3():
    bad = _set_path(v3_ok(), "constraints.max_load_height_mm", v3_ok()["pallet"]["height_mm"])
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(bad)
    assert ("constraints", "max_load_height_mm") in _locs(exc_info.value)


def test_max_load_height_rule_also_applies_with_inner_null():
    bad = _set_path(v3_no_inner(), "constraints.max_load_height_mm", v3_ok()["pallet"]["height_mm"])
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(bad)
    assert ("constraints", "max_load_height_mm") in _locs(exc_info.value)


def test_max_gross_weight_must_exceed_pallet_weight_on_v3():
    bad = _set_path(v3_ok(), "constraints.max_gross_weight_kg", v3_ok()["pallet"]["weight_kg"])
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputsV3.model_validate(bad)
    assert ("constraints", "max_gross_weight_kg") in _locs(exc_info.value)
