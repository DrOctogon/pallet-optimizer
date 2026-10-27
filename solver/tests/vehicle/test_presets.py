"""Tests for `vehicle.presets` (task T1): the §6.3 preset table, all 8
keys, exact values (including the US vans' `in x 25.4` exactness and the
exact `40000 lb -> kg` payload), and that W1's `name`/`source` strings are
mirrored verbatim (`web/src/lib/vehicleDefaults.ts`).
"""

import pytest
from palletopt_solver.vehicle.presets import VEHICLE_PRESETS

_IN = 25.4
_US_VAN_PAYLOAD_KG = 40000 * 0.45359237


def _preset(key: str):
    return next(p for p in VEHICLE_PRESETS if p.key == key)


def test_exactly_8_presets_in_spec_order():
    assert [p.key for p in VEHICLE_PRESETS] == [
        "iso-20",
        "iso-40",
        "iso-40hc",
        "iso-45hc",
        "us-53-van",
        "us-48-van",
        "eu-136-curtain",
        "eu-136-mega",
    ]


@pytest.mark.parametrize(
    "key,name,kind,inside,door,payload",
    [
        ("iso-20", "20' container", "container", (5898, 2352, 2393), (2340, 2274), 28200),
        ("iso-40", "40' container", "container", (12032, 2352, 2393), (2340, 2274), 26700),
        ("iso-40hc", "40' high cube", "container", (12032, 2352, 2698), (2340, 2577), 26460),
        ("iso-45hc", "45' high cube", "container", (13556, 2352, 2698), (2340, 2585), 25660),
        (
            "us-53-van",
            "53' dry van",
            "trailer",
            (630 * _IN, 98 * _IN, 108 * _IN),
            (94 * _IN, 94 * _IN),
            _US_VAN_PAYLOAD_KG,
        ),
        (
            "us-48-van",
            "48' dry van",
            "trailer",
            (570 * _IN, 98 * _IN, 108 * _IN),
            (94 * _IN, 94 * _IN),
            _US_VAN_PAYLOAD_KG,
        ),
        ("eu-136-curtain", "13.6 m curtainsider", "trailer", (13600, 2450, 2600), (2450, 2600), 24000),
        ("eu-136-mega", "13.6 m mega trailer", "trailer", (13600, 2480, 3000), (2480, 3000), 22000),
    ],
)
def test_preset_table_values(key, name, kind, inside, door, payload):
    v = _preset(key)
    assert v.name == name
    assert v.kind == kind
    assert (v.inside_mm.length, v.inside_mm.width, v.inside_mm.height) == inside
    assert (v.door_mm.width, v.door_mm.height) == door
    assert v.max_payload_kg == payload
    assert v.source != ""


def test_us_van_dims_are_exactly_in_times_25_4():
    us53 = _preset("us-53-van")
    assert us53.inside_mm.length == 16002.0
    assert us53.inside_mm.width == 2489.2
    assert us53.inside_mm.height == 2743.2
    assert us53.door_mm.width == 2387.6
    assert us53.door_mm.height == 2387.6

    us48 = _preset("us-48-van")
    assert us48.inside_mm.length == 14478.0
    assert us48.inside_mm.width == 2489.2
    assert us48.inside_mm.height == 2743.2
    assert us48.door_mm.width == 2387.6
    assert us48.door_mm.height == 2387.6


def test_us_van_payload_is_exact_40000lb_in_kg():
    assert _preset("us-53-van").max_payload_kg == 18143.6948
    assert _preset("us-48-van").max_payload_kg == 18143.6948


# W1's verbatim `name`/`source` strings (web/src/lib/vehicleDefaults.ts, commit 2acaced):
# the later catalog equality test (another lane) depends on an exact match.
_W1_NAME_SOURCE = {
    "iso-20": ("20' container", "Maersk and Hapag-Lloyd spec sheets; payload: the lower of the two"),
    "iso-40": (
        "40' container",
        "Maersk and Hapag-Lloyd spec sheets; lower of Hapag-Lloyd 26,700 vs Maersk 28,800",
    ),
    "iso-40hc": ("40' high cube", "Maersk and Hapag-Lloyd spec sheets; lower ends"),
    "iso-45hc": ("45' high cube", "Hapag-Lloyd published ranges, lower ends"),
    "us-53-van": (
        "53' dry van",
        "migway, repackify, otrucking, cargo-planner; door: majority view",
    ),
    "us-48-van": ("48' dry van", "migway, repackify, otrucking, cargo-planner"),
    "eu-136-curtain": (
        "13.6 m curtainsider",
        "loadoptima, calcargo, loadplan; side loading, so the door equals the inside cross-section",
    ),
    "eu-136-mega": ("13.6 m mega trailer", "loadoptima, calcargo, loadplan"),
}


@pytest.mark.parametrize("key,name,source", [(k, n, s) for k, (n, s) in _W1_NAME_SOURCE.items()])
def test_name_and_source_mirror_w1_verbatim(key, name, source):
    v = _preset(key)
    assert v.name == name
    assert v.source == source


def test_every_preset_has_non_custom_kind():
    assert all(p.kind in ("container", "trailer") for p in VEHICLE_PRESETS)


def test_presets_are_valid_vehicles_door_within_inside():
    for v in VEHICLE_PRESETS:
        assert v.door_mm.width <= v.inside_mm.width
        assert v.door_mm.height <= v.inside_mm.height
