import copy

import pytest
from palletopt_solver.models import (
    AxisPair,
    Case,
    Constraints,
    Inputs,
    OptAxisPair,
)
from pydantic import ValidationError


def ok() -> dict:
    """A valid Inputs dict matching the Wire Format example exactly."""
    return {
        "schema_version": 1,
        "mode": "single_sku_case",
        "case": {
            "id": None,
            "length_mm": 406.4,
            "width_mm": 304.8,
            "height_mm": 254.0,
            "weight_kg": 9.97903214,
            "allowed_upright": ["H"],
        },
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


def test_valid_inputs_roundtrip():
    assert Inputs.model_validate(ok()).model_dump(mode="json") == ok()


def test_rejects_unknown_schema_version():
    with pytest.raises(ValidationError):
        Inputs.model_validate(ok() | {"schema_version": 2})


def test_rejects_unknown_mode():
    with pytest.raises(ValidationError):
        Inputs.model_validate(ok() | {"mode": "mixed"})


def test_rejects_extra_field():
    bad = copy.deepcopy(ok())
    bad["case"] = bad["case"] | {"colour": "red"}
    with pytest.raises(ValidationError):
        Inputs.model_validate(bad)


@pytest.mark.parametrize(
    "path,value",
    [
        ("case.length_mm", 0.999),
        ("case.length_mm", 20000.001),
        ("case.weight_kg", 0),
        ("case.weight_kg", 10000.1),
        ("pallet.weight_kg", -1),
        ("constraints.max_overhang_mm.length", -0.1),
        ("constraints.max_underhang_mm.width", -1),
        ("constraints.max_layers", 0),
        ("case.allowed_upright", []),
        ("case.allowed_upright", ["H", "H"]),
    ],
)
def test_field_validation(path, value):
    bad = _set_path(ok(), path, value)
    expected = tuple(path.split("."))
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(bad)

    locs = []
    for err in exc_info.value.errors():
        loc = err["loc"]
        # Ignore trailing index elements for list-field errors (e.g. duplicate
        # items reported per-element rather than for the list as a whole).
        while loc and isinstance(loc[-1], int):
            loc = loc[:-1]
        locs.append(loc)
    assert expected in locs


def test_height_must_exceed_pallet():
    bad = _set_path(ok(), "constraints.max_load_height_mm", ok()["pallet"]["height_mm"])
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(bad)
    locs = [err["loc"] for err in exc_info.value.errors()]
    assert ("constraints", "max_load_height_mm") in locs


def test_gross_must_exceed_pallet_weight():
    bad = _set_path(ok(), "constraints.max_gross_weight_kg", ok()["pallet"]["weight_kg"])
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(bad)
    locs = [err["loc"] for err in exc_info.value.errors()]
    assert ("constraints", "max_gross_weight_kg") in locs


def test_defaults():
    constraints = Constraints(max_load_height_mm=1524.0, max_gross_weight_kg=997.9032)
    assert constraints.max_overhang_mm == AxisPair(length=0, width=0)
    assert constraints.max_underhang_mm == OptAxisPair(length=None, width=None)
    assert constraints.max_layers is None

    case = Case(length_mm=406.4, width_mm=304.8, height_mm=254.0, weight_kg=9.97903214)
    assert case.allowed_upright == ["H"]


def test_case_and_pallet_length_floor_is_ge_1_not_gt_0():
    """Case/Pallet length/width/height are `ge=1` mm (task F-A requirement
    1), not `gt=0`: this is what closes the a==0 infinite-loop DoS at its
    source (`raster.raster_points` with a quantized-to-0 footprint)."""
    bad = _set_path(ok(), "case.length_mm", 0.0001)
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(bad)
    locs = [tuple(err["loc"]) for err in exc_info.value.errors()]
    assert ("case", "length_mm") in locs

    # Exactly 1 mm is the floor, and is legal.
    ok_at_floor = _set_path(ok(), "case.length_mm", 1.0)
    ok_at_floor = _set_path(ok_at_floor, "case.width_mm", 1.0)
    ok_at_floor = _set_path(ok_at_floor, "pallet.length_mm", 1.0)
    # Keep the pallet wide enough to fit a 1mm case so no other check trips.
    ok_at_floor = _set_path(ok_at_floor, "pallet.width_mm", 1.0)
    Inputs.model_validate(ok_at_floor)  # must not raise

    bad_pallet = _set_path(ok(), "pallet.length_mm", 0.5)
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(bad_pallet)
    locs = [tuple(err["loc"]) for err in exc_info.value.errors()]
    assert ("pallet", "length_mm") in locs
