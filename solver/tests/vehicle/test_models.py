"""Tests for `vehicle.models` (task T1): Wire Format vehicle-load v1
(spec §6.1-6.2) parsing, bounds at their edges, cross-field door checks,
and the request-size limits (§6.5) raised by `VehicleLoadInputs`.
"""

import copy

import pytest
from palletopt_solver.vehicle.models import Vehicle, VehicleLoadInputs
from pydantic import ValidationError


def ok_vehicle() -> dict:
    return {
        "key": "custom",
        "name": "Test vehicle",
        "kind": "custom",
        "inside_mm": {"length": 12000.0, "width": 2400.0, "height": 2600.0},
        "door_mm": {"width": 2300.0, "height": 2500.0},
        "max_payload_kg": 20000.0,
        "source": "",
    }


def ok_load(
    key: str = "load-1",
    length: float = 1200.0,
    width: float = 1000.0,
    height: float = 1500.0,
    weight: float = 500.0,
    units: int = 10,
) -> dict:
    return {
        "key": key,
        "length_mm": length,
        "width_mm": width,
        "height_mm": height,
        "gross_weight_kg": weight,
        "units": units,
    }


def ok_inputs() -> dict:
    return {
        "schema_version": 1,
        "mode": "vehicle_load",
        "vehicle": ok_vehicle(),
        "loads": [ok_load()],
        "gap_mm": 0.0,
        "allow_rotation": True,
    }


def _set_path(data: dict, path: str, value) -> dict:
    """Like the casedesign test helper, but also indexes into lists with
    numeric path segments (e.g. `loads.0.length_mm`)."""
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[int(key)] if key.isdigit() else node[key]
    last = keys[-1]
    last_key: int | str = int(last) if last.isdigit() else last
    node[last_key] = value
    return data


def _locs(exc: ValidationError) -> list[tuple]:
    """Field paths with list indices dropped (they can appear anywhere in
    the loc, e.g. `("loads", 0, "length_mm")`, unlike the casedesign
    helper this mirrors, whose indices are always trailing)."""
    locs = []
    for err in exc.errors():
        locs.append(tuple(part for part in err["loc"] if not isinstance(part, int)))
    return locs


def _messages(exc: ValidationError) -> list[str]:
    return [err["msg"] for err in exc.errors()]


def test_wire_format_v1_request_parses():
    inputs = VehicleLoadInputs.model_validate(ok_inputs())
    assert inputs.schema_version == 1
    assert inputs.mode == "vehicle_load"
    assert inputs.vehicle.key == "custom"
    assert inputs.loads[0].key == "load-1"
    assert inputs.gap_mm == 0.0
    assert inputs.allow_rotation is True


def test_wire_format_v1_round_trips():
    assert VehicleLoadInputs.model_validate(ok_inputs()).model_dump(mode="json") == ok_inputs()


def test_gap_mm_and_allow_rotation_default():
    data = ok_inputs()
    del data["gap_mm"]
    del data["allow_rotation"]
    inputs = VehicleLoadInputs.model_validate(data)
    assert inputs.gap_mm == 0.0
    assert inputs.allow_rotation is True


# --- §6.1 bounds at their edges -----------------------------------------


@pytest.mark.parametrize(
    "path,value,expected_loc",
    [
        # Vehicle.inside_mm: length 1,000..20,000, width 1,000..3,500, height 1,000..4,500.
        ("vehicle.inside_mm.length", 999.9, ("vehicle", "inside_mm", "length")),
        ("vehicle.inside_mm.length", 20000.1, ("vehicle", "inside_mm", "length")),
        ("vehicle.inside_mm.width", 999.9, ("vehicle", "inside_mm", "width")),
        ("vehicle.inside_mm.width", 3500.1, ("vehicle", "inside_mm", "width")),
        ("vehicle.inside_mm.height", 999.9, ("vehicle", "inside_mm", "height")),
        ("vehicle.inside_mm.height", 4500.1, ("vehicle", "inside_mm", "height")),
        # Vehicle.door_mm: each 500..5,000.
        ("vehicle.door_mm.width", 499.9, ("vehicle", "door_mm", "width")),
        ("vehicle.door_mm.width", 5000.1, ("vehicle", "door_mm", "width")),
        ("vehicle.door_mm.height", 499.9, ("vehicle", "door_mm", "height")),
        ("vehicle.door_mm.height", 5000.1, ("vehicle", "door_mm", "height")),
        # Vehicle.max_payload_kg: > 0, <= 60,000.
        ("vehicle.max_payload_kg", 0, ("vehicle", "max_payload_kg")),
        ("vehicle.max_payload_kg", 60000.1, ("vehicle", "max_payload_kg")),
        # UnitLoad footprint sides 300..5,000 mm; height 1..4,500 mm.
        ("loads.0.length_mm", 299.9, ("loads", "length_mm")),
        ("loads.0.length_mm", 5000.1, ("loads", "length_mm")),
        ("loads.0.width_mm", 299.9, ("loads", "width_mm")),
        ("loads.0.width_mm", 5000.1, ("loads", "width_mm")),
        ("loads.0.height_mm", 0, ("loads", "height_mm")),
        ("loads.0.height_mm", 4500.1, ("loads", "height_mm")),
        ("loads.0.gross_weight_kg", 0, ("loads", "gross_weight_kg")),
        ("loads.0.units", 0, ("loads", "units")),
        # VehicleLoadInputs.gap_mm: 0..200.
        ("gap_mm", -0.1, ("gap_mm",)),
        ("gap_mm", 200.1, ("gap_mm",)),
    ],
)
def test_field_bound_violations(path, value, expected_loc):
    bad = _set_path(ok_inputs(), path, value)
    with pytest.raises(ValidationError) as exc_info:
        VehicleLoadInputs.model_validate(bad)
    assert expected_loc in _locs(exc_info.value)


@pytest.mark.parametrize(
    "path,value",
    [
        ("vehicle.inside_mm.length", 1000.0),
        ("vehicle.inside_mm.length", 20000.0),
        ("vehicle.inside_mm.width", 1000.0),
        ("vehicle.inside_mm.width", 3500.0),
        ("vehicle.inside_mm.height", 1000.0),
        ("vehicle.inside_mm.height", 4500.0),
        ("vehicle.door_mm.width", 500.0),
        ("vehicle.door_mm.height", 500.0),
        ("vehicle.max_payload_kg", 60000.0),
        ("loads.0.length_mm", 300.0),
        ("loads.0.length_mm", 5000.0),
        ("loads.0.width_mm", 300.0),
        ("loads.0.height_mm", 4500.0),
        ("gap_mm", 0.0),
        ("gap_mm", 200.0),
    ],
)
def test_field_bound_edges_accepted(path, value):
    good = _set_path(ok_inputs(), path, value)
    # Door bounds must stay <= inside: widen inside for a door-edge test,
    # shrink door for an inside-edge test that would otherwise orphan it.
    if path == "vehicle.door_mm.width":
        good = _set_path(good, "vehicle.inside_mm.width", max(value, good["vehicle"]["inside_mm"]["width"]))
    if path == "vehicle.door_mm.height":
        good = _set_path(good, "vehicle.inside_mm.height", max(value, good["vehicle"]["inside_mm"]["height"]))
    if path == "vehicle.inside_mm.width":
        good = _set_path(good, "vehicle.door_mm.width", min(value, good["vehicle"]["door_mm"]["width"]))
    if path == "vehicle.inside_mm.height":
        good = _set_path(good, "vehicle.door_mm.height", min(value, good["vehicle"]["door_mm"]["height"]))
    VehicleLoadInputs.model_validate(good)  # must not raise


# --- Cross-field: door larger than inside -------------------------------


def test_door_wider_than_inside_rejected():
    bad = _set_path(ok_inputs(), "vehicle.door_mm.width", 2500.0)  # inside width is 2400
    with pytest.raises(ValidationError) as exc_info:
        VehicleLoadInputs.model_validate(bad)
    assert ("vehicle", "door_mm", "width") in _locs(exc_info.value)


def test_door_taller_than_inside_rejected():
    bad = _set_path(ok_inputs(), "vehicle.door_mm.height", 2700.0)  # inside height is 2600
    with pytest.raises(ValidationError) as exc_info:
        VehicleLoadInputs.model_validate(bad)
    assert ("vehicle", "door_mm", "height") in _locs(exc_info.value)


def test_vehicle_standalone_door_wider_than_inside_rejected():
    bad = ok_vehicle() | {"door_mm": {"width": 2500.0, "height": 2500.0}}
    with pytest.raises(ValidationError) as exc_info:
        Vehicle.model_validate(bad)
    assert ("door_mm", "width") in _locs(exc_info.value)


def test_vehicle_standalone_door_equal_to_inside_accepted():
    good = ok_vehicle() | {"door_mm": {"width": 2400.0, "height": 2600.0}}
    Vehicle.model_validate(good)  # must not raise: <=, not <


# --- §6.5 request limits --------------------------------------------------


def test_201_loads_rejected():
    data = ok_inputs()
    data["loads"] = [ok_load(key=f"load-{i}") for i in range(201)]
    with pytest.raises(ValidationError) as exc_info:
        VehicleLoadInputs.model_validate(data)
    assert ("loads",) in _locs(exc_info.value)


def test_200_loads_accepted():
    data = ok_inputs()
    data["loads"] = [ok_load(key=f"load-{i}") for i in range(200)]
    VehicleLoadInputs.model_validate(data)  # must not raise


def test_51_distinct_footprints_rejected_with_count_in_message():
    data = ok_inputs()
    data["loads"] = [
        ok_load(key=f"load-{i}", length=1000.0 + i, width=900.0, height=1200.0, weight=100.0, units=1)
        for i in range(51)
    ]
    with pytest.raises(ValidationError) as exc_info:
        VehicleLoadInputs.model_validate(data)
    assert ("loads",) in _locs(exc_info.value)
    assert any("51" in msg for msg in _messages(exc_info.value))


def test_51_loads_sharing_2_footprints_passes():
    data = ok_inputs()
    loads = []
    for i in range(51):
        length = 1000.0 if i % 2 == 0 else 1100.0
        loads.append(
            ok_load(key=f"load-{i}", length=length, width=900.0, height=1200.0, weight=100.0, units=1)
        )
    data["loads"] = loads
    VehicleLoadInputs.model_validate(data)  # must not raise


def test_50_solvable_plus_1_too_tall_distinct_footprint_passes():
    # R6: the too-tall load's footprint doesn't need a floor solve, so
    # it doesn't count toward the 50-footprint cap even though, taken on
    # its own dims, its footprint is unique among all 51 loads.
    data = ok_inputs()
    loads = [
        ok_load(key=f"load-{i}", length=1000.0 + i, width=900.0, height=1200.0, weight=100.0, units=1)
        for i in range(50)
    ]
    loads.append(
        ok_load(
            key="too-tall", length=5000.0, width=2000.0, height=2700.0, weight=100.0, units=1
        )  # ok_vehicle()'s inside height is 2600: TOO_TALL, and a unique footprint
    )
    data["loads"] = loads
    VehicleLoadInputs.model_validate(data)  # must not raise: only 50 footprints are counted


def test_51_solvable_distinct_footprints_still_rejected():
    # Contrast with the test above: when all 51 distinct footprints
    # actually need a floor solve (none fails height or the door), the
    # cap still rejects the request.
    data = ok_inputs()
    data["loads"] = [
        ok_load(key=f"load-{i}", length=1000.0 + i, width=900.0, height=1200.0, weight=100.0, units=1)
        for i in range(51)
    ]
    with pytest.raises(ValidationError) as exc_info:
        VehicleLoadInputs.model_validate(data)
    assert ("loads",) in _locs(exc_info.value)
    assert any("51" in msg for msg in _messages(exc_info.value))


def test_unit_load_key_over_120_chars_rejected():
    bad = _set_path(ok_inputs(), "loads.0.key", "x" * 121)
    with pytest.raises(ValidationError) as exc_info:
        VehicleLoadInputs.model_validate(bad)
    assert ("loads", "key") in _locs(exc_info.value)
