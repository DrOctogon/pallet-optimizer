"""Tests for `casedesign.models` (task P1): Wire Format v2 parsing, §4.4
boundaries, and the CaseDesignInputs cross-field rules (library ids and
the slice-1-style height/weight checks).
"""

import copy

import pytest
from palletopt_solver.casedesign.models import (
    CaseDesignInputs,
)
from pydantic import ValidationError


def ok() -> dict:
    """The Wire Format v2 `CaseDesignInputs` request JSON, verbatim from
    the plan's 'Wire Format v2' section."""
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


def test_wire_format_v2_request_parses():
    inputs = CaseDesignInputs.model_validate(ok())
    assert inputs.schema_version == 2
    assert inputs.mode == "case_design"
    assert inputs.sizing.kind == "search"
    assert inputs.sizing.counts == [12]


def test_wire_format_v2_round_trips():
    assert CaseDesignInputs.model_validate(ok()).model_dump(mode="json") == ok()


def test_rejects_schema_version_1():
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputs.model_validate(ok() | {"schema_version": 1})
    assert ("schema_version",) in _locs(exc_info.value)


@pytest.mark.parametrize(
    "path,value,expected_loc",
    [
        ("product.length_mm", 0.9, ("product", "length_mm")),
        ("product.length_mm", 5000.1, ("product", "length_mm")),
        ("product.weight_kg", 0, ("product", "weight_kg")),
        # Sizing is a discriminated union, so pydantic's own loc includes
        # the matched variant tag ("search") between "sizing" and the field.
        ("sizing.counts", [0], ("sizing", "search", "counts")),
        ("sizing.counts", [501], ("sizing", "search", "counts")),
        ("sizing.counts", list(range(1, 62)), ("sizing", "search", "counts")),  # 61 entries
        ("case.board.caliper_mm", 0.05, ("case", "board", "caliper_mm")),
        ("case.board.grammage_gsm", 49, ("case", "board", "grammage_gsm")),
        ("case.rounding_mm", 26, ("case", "rounding_mm")),
        # §4.4 grammage range (50-3,000 g/m^2) applies to dividers too, not
        # just Board (Fix round 1).
        ("case.dividers.grammage_gsm", 49, ("case", "dividers", "grammage_gsm")),
        ("case.dividers.grammage_gsm", 3000.1, ("case", "dividers", "grammage_gsm")),
    ],
)
def test_field_bound_violations(path, value, expected_loc):
    bad = _set_path(ok(), path, value)
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputs.model_validate(bad)
    assert expected_loc in _locs(exc_info.value)


@pytest.mark.parametrize("path,value", [("product.length_mm", 1), ("product.length_mm", 5000)])
def test_product_dim_bounds_accepted(path, value):
    good = _set_path(ok(), path, value)
    CaseDesignInputs.model_validate(good)  # must not raise


@pytest.mark.parametrize("value", [50, 3000])
def test_dividers_grammage_bounds_accepted(value):
    good = _set_path(ok(), "case.dividers.grammage_gsm", value)
    CaseDesignInputs.model_validate(good)  # must not raise


@pytest.mark.parametrize(
    "path,value",
    [
        ("case.allowances", {"length_t": 10.5, "width_t": 2, "height_t": 4}),
    ],
)
def test_allowances_bound_violation(path, value):
    bad = _set_path(ok(), path, value)
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputs.model_validate(bad)
    locs = _locs(exc_info.value)
    assert any(loc[: len(path.split("."))] == tuple(path.split(".")) for loc in locs)


@pytest.mark.parametrize("field", ["product.allowed_upright", "case.allowed_upright"])
def test_allowed_upright_duplicate_rejected(field):
    bad = _set_path(ok(), field, ["H", "H"])
    with pytest.raises(ValidationError):
        CaseDesignInputs.model_validate(bad)


@pytest.mark.parametrize("field", ["product.allowed_upright", "case.allowed_upright"])
def test_allowed_upright_empty_rejected(field):
    bad = _set_path(ok(), field, [])
    with pytest.raises(ValidationError):
        CaseDesignInputs.model_validate(bad)


def test_library_sizing_ids_must_match_library_cases_set_and_order():
    lib_case = {
        "id": "case-1",
        "name": "My case",
        "basis": "inside",
        "dims_mm": {"length": 400.0, "width": 150.0, "height": 200.0},
        "style": "rsc",
        "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
        "allowances": {"length_t": 2, "width_t": 2, "height_t": 4},
        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
        "rounding_mm": 1.0,
    }
    data = _set_path(ok(), "sizing", {"kind": "library", "case_ids": ["case-1"]})
    data = _set_path(data, "library_cases", [lib_case])
    CaseDesignInputs.model_validate(data)  # must not raise: ids match, 1:1

    # Mismatched set.
    bad_set = _set_path(data, "sizing", {"kind": "library", "case_ids": ["case-2"]})
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputs.model_validate(bad_set)
    assert ("library_cases",) in _locs(exc_info.value)

    # Mismatched order (two cases, same set, different order).
    lib_case_2 = lib_case | {"id": "case-2"}
    two_cases_data = _set_path(data, "library_cases", [lib_case, lib_case_2])
    two_cases_data = _set_path(
        two_cases_data, "sizing", {"kind": "library", "case_ids": ["case-1", "case-2"]}
    )
    CaseDesignInputs.model_validate(two_cases_data)  # must not raise

    bad_order = _set_path(two_cases_data, "sizing", {"kind": "library", "case_ids": ["case-2", "case-1"]})
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputs.model_validate(bad_order)
    assert ("library_cases",) in _locs(exc_info.value)


def test_fixed_sizing_with_outside_basis_parses():
    data = _set_path(
        ok(),
        "sizing",
        {"kind": "fixed", "basis": "outside", "dims_mm": {"length": 408.0, "width": 158.0, "height": 216.0}},
    )
    inputs = CaseDesignInputs.model_validate(data)
    assert inputs.sizing.kind == "fixed"
    assert inputs.sizing.basis == "outside"


def test_max_load_height_must_exceed_pallet_height():
    bad = _set_path(ok(), "constraints.max_load_height_mm", ok()["pallet"]["height_mm"])
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputs.model_validate(bad)
    assert ("constraints", "max_load_height_mm") in _locs(exc_info.value)


def test_max_gross_weight_must_exceed_pallet_weight():
    bad = _set_path(ok(), "constraints.max_gross_weight_kg", ok()["pallet"]["weight_kg"])
    with pytest.raises(ValidationError) as exc_info:
        CaseDesignInputs.model_validate(bad)
    assert ("constraints", "max_gross_weight_kg") in _locs(exc_info.value)
