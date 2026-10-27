"""Self-check for the independent mixed-pallet result oracle (task T1).

Every `MixedPalletResult` here is hand-built wire data, not produced by the
solver -- the property test over >= 200 seeded instances using this oracle
is added in task S5. One valid fixture (shaped like criterion 11) and one
fixture per criterion-5 violation type; each violation fixture must come
back with at least one reported violation, and the valid fixture with none.
"""

from __future__ import annotations

import copy

from palletopt_solver.mixed.models import MixedPalletInputs, MixedPalletResult

from mixed.oracle import check_result


def _set(data: dict, path: str, value: object) -> dict:
    """Deep-copy `data` and set the dotted/indexed `path` to `value` (same
    helper shape as `test_models.py`'s `_set_path`)."""
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[int(key) if key.isdigit() else key]
    last = keys[-1]
    node[int(last) if last.isdigit() else last] = value
    return data


def _del(data: dict, path: str) -> dict:
    """Deep-copy `data` and delete the element at the dotted/indexed `path`."""
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[int(key) if key.isdigit() else key]
    last = keys[-1]
    del node[int(last) if last.isdigit() else last]
    return data


def _base_inputs() -> dict:
    """GMA-ish pallet, one SKU A (500x500x200 mm, 10 kg), qty 4: two full
    layers of two cases each, stacked exactly in two columns."""
    return {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "skus": [
            {
                "sku_id": "A",
                "name": None,
                "length_mm": 500.0,
                "width_mm": 500.0,
                "height_mm": 200.0,
                "weight_kg": 10.0,
                "qty": 4,
                "allowed_upright": ["H"],
                "max_load_on_top_kg": None,
                "top_only": False,
            }
        ],
        "pallet": {
            "name": "Test pallet",
            "length_mm": 1000.0,
            "width_mm": 1000.0,
            "height_mm": 100.0,
            "weight_kg": 20.0,
        },
        "constraints": {
            "max_load_height_mm": 600.0,
            "max_gross_weight_kg": 200.0,
            "min_support_frac": 0.75,
        },
    }


def _placement(sku_id: str, x: float, y: float, z: float, build_order: int) -> dict:
    return {
        "sku_id": sku_id,
        "x_mm": x,
        "y_mm": y,
        "z_mm": z,
        "dx_mm": 500.0,
        "dy_mm": 500.0,
        "dz_mm": 200.0,
        "upright": "H",
        "build_order": build_order,
    }


def _base_result() -> dict:
    """Two full layers of SKU A, columns stacked exactly: 100% support,
    build_order 1..4 bottom-up, no crush limit, within every limit."""
    layer0 = {
        "index": 0,
        "kind": "full",
        "z_mm": 0.0,
        "height_mm": 200.0,
        "weight_kg": 20.0,
        "placements": [
            _placement("A", 0.0, 0.0, 0.0, 1),
            _placement("A", 500.0, 0.0, 0.0, 2),
        ],
    }
    layer1 = {
        "index": 1,
        "kind": "full",
        "z_mm": 200.0,
        "height_mm": 200.0,
        "weight_kg": 20.0,
        "placements": [
            _placement("A", 0.0, 0.0, 200.0, 3),
            _placement("A", 500.0, 0.0, 200.0, 4),
        ],
    }
    build = {
        "build_id": "B1",
        "copies": 1,
        "load_height_mm": 500.0,
        "gross_weight_kg": 60.0,
        "sku_counts": [{"sku_id": "A", "cases": 4}],
        "layers": [layer0, layer1],
    }
    return {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "summary": {
            "pallets": 1,
            "builds": 1,
            "cases": 4,
            "lower_bound": {"volume": 1, "weight": 1, "value": 1},
            "volume_used_frac": 0.4,
            "full_layers": 2,
            "mixed_layers": 0,
            "strategy": "separate",
            "plan": "separate",
            "top_only_pallets": 0,
        },
        "builds": [build],
        "sku_totals": [{"sku_id": "A", "requested": 4, "placed": 4, "unplaceable": 0}],
        "unplaceable": [],
        "meta": {
            "timings_ms": {"harvest": 0.0, "plans": 0.0, "assemble": 0.0, "total": 0.0},
            "pool_degraded": False,
            "plans_tried": [{"plan": "separate", "pallets": 1, "abandoned": False}],
        },
    }


def _check(inputs_data: dict, result_data: dict) -> list[str]:
    return check_result(
        MixedPalletInputs.model_validate(inputs_data),
        MixedPalletResult.model_validate(result_data),
    )


def test_valid_result_has_no_violations():
    assert _check(_base_inputs(), _base_result()) == []


def test_overlap_within_a_layer_is_reported():
    bad = _set(_base_result(), "builds.0.layers.0.placements.1.x_mm", 400.0)
    violations = _check(_base_inputs(), bad)
    assert any("overlap" in v for v in violations)


def test_case_out_of_deck_is_reported():
    bad = _set(_base_result(), "builds.0.layers.0.placements.1.x_mm", 600.0)
    violations = _check(_base_inputs(), bad)
    assert any("out of deck" in v for v in violations)


def test_support_below_threshold_is_reported():
    # Shift layer-1's first case up by 150 mm in y: it keeps full x overlap
    # with layer-0's first case but only 350 of its 500 mm depth sits over
    # flush support (350 / 500 = 70%, below the 75% minimum).
    bad = _set(_base_result(), "builds.0.layers.1.placements.0.y_mm", 150.0)
    violations = _check(_base_inputs(), bad)
    assert any("supported" in v for v in violations)


def test_non_flush_support_does_not_count():
    """C3: a shorter, non-flush case contributes nothing to support, even
    directly underneath -- only flush-topped cases of the layer below do."""
    inputs = _base_inputs()
    inputs["skus"] = [
        {
            "sku_id": "A",
            "name": None,
            "length_mm": 500.0,
            "width_mm": 500.0,
            "height_mm": 200.0,
            "weight_kg": 10.0,
            "qty": 1,
            "allowed_upright": ["H"],
            "max_load_on_top_kg": None,
            "top_only": False,
        },
        {
            "sku_id": "C",
            "name": None,
            "length_mm": 500.0,
            "width_mm": 500.0,
            "height_mm": 150.0,
            "weight_kg": 8.0,
            "qty": 1,
            "allowed_upright": ["H"],
            "max_load_on_top_kg": None,
            "top_only": False,
        },
        {
            "sku_id": "B",
            "name": None,
            "length_mm": 500.0,
            "width_mm": 500.0,
            "height_mm": 150.0,
            "weight_kg": 5.0,
            "qty": 1,
            "allowed_upright": ["H"],
            "max_load_on_top_kg": None,
            "top_only": False,
        },
    ]
    result = {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "summary": {
            "pallets": 1,
            "builds": 1,
            "cases": 3,
            "lower_bound": {"volume": 1, "weight": 1, "value": 1},
            "volume_used_frac": 0.3,
            "full_layers": 0,
            "mixed_layers": 2,
            "strategy": "mixed",
            "plan": "mixed/extreme_point/0",
            "top_only_pallets": 0,
        },
        "builds": [
            {
                "build_id": "B1",
                "copies": 1,
                "load_height_mm": 450.0,
                "gross_weight_kg": 43.0,
                "sku_counts": [
                    {"sku_id": "A", "cases": 1},
                    {"sku_id": "C", "cases": 1},
                    {"sku_id": "B", "cases": 1},
                ],
                "layers": [
                    {
                        "index": 0,
                        "kind": "mixed",
                        "z_mm": 0.0,
                        "height_mm": 200.0,
                        "weight_kg": 18.0,
                        "placements": [
                            {
                                "sku_id": "A",
                                "x_mm": 0.0,
                                "y_mm": 0.0,
                                "z_mm": 0.0,
                                "dx_mm": 500.0,
                                "dy_mm": 500.0,
                                "dz_mm": 200.0,
                                "upright": "H",
                                "build_order": 1,
                            },
                            {
                                "sku_id": "C",
                                "x_mm": 500.0,
                                "y_mm": 0.0,
                                "z_mm": 0.0,
                                "dx_mm": 500.0,
                                "dy_mm": 500.0,
                                "dz_mm": 150.0,
                                "upright": "H",
                                "build_order": 2,
                            },
                        ],
                    },
                    {
                        "index": 1,
                        "kind": "mixed",
                        "z_mm": 200.0,
                        "height_mm": 150.0,
                        "weight_kg": 5.0,
                        "placements": [
                            {
                                "sku_id": "B",
                                "x_mm": 500.0,
                                "y_mm": 0.0,
                                "z_mm": 200.0,
                                "dx_mm": 500.0,
                                "dy_mm": 500.0,
                                "dz_mm": 150.0,
                                "upright": "H",
                                "build_order": 3,
                            }
                        ],
                    },
                ],
            }
        ],
        "sku_totals": [
            {"sku_id": "A", "requested": 1, "placed": 1, "unplaceable": 0},
            {"sku_id": "C", "requested": 1, "placed": 1, "unplaceable": 0},
            {"sku_id": "B", "requested": 1, "placed": 1, "unplaceable": 0},
        ],
        "unplaceable": [],
        "meta": {
            "timings_ms": {},
            "pool_degraded": False,
            "plans_tried": [{"plan": "mixed/extreme_point/0", "pallets": 1, "abandoned": False}],
        },
    }
    violations = check_result(
        MixedPalletInputs.model_validate(inputs), MixedPalletResult.model_validate(result)
    )
    assert any("supported" in v for v in violations)


def test_crush_over_limit_is_reported():
    inputs = _set(_base_inputs(), "skus.0.max_load_on_top_kg", 5.0)
    violations = _check(inputs, _base_result())
    assert any("max_load_on_top_kg" in v for v in violations)


def test_top_only_sku_outside_top_layer_is_reported():
    inputs = _set(_base_inputs(), "skus.0.top_only", True)
    violations = _check(inputs, _base_result())
    assert any("top-only" in v for v in violations)


def test_load_height_over_limit_is_reported():
    inputs = _set(_base_inputs(), "constraints.max_load_height_mm", 450.0)
    violations = _check(inputs, _base_result())
    assert any("load height" in v for v in violations)


def test_gross_weight_over_limit_is_reported():
    inputs = _set(_base_inputs(), "constraints.max_gross_weight_kg", 50.0)
    violations = _check(inputs, _base_result())
    assert any("gross weight" in v for v in violations)


def test_density_increasing_bottom_up_is_reported():
    """C5: a heavier layer directly above a lighter one (same footprint, so
    support is untouched) must be reported -- density must not increase."""
    inputs = _base_inputs()
    inputs["skus"] = [
        {
            "sku_id": "A",
            "name": None,
            "length_mm": 500.0,
            "width_mm": 500.0,
            "height_mm": 200.0,
            "weight_kg": 5.0,
            "qty": 2,
            "allowed_upright": ["H"],
            "max_load_on_top_kg": None,
            "top_only": False,
        },
        {
            "sku_id": "E",
            "name": None,
            "length_mm": 500.0,
            "width_mm": 500.0,
            "height_mm": 200.0,
            "weight_kg": 30.0,
            "qty": 2,
            "allowed_upright": ["H"],
            "max_load_on_top_kg": None,
            "top_only": False,
        },
    ]
    result = _base_result()
    result["builds"][0]["layers"][0]["weight_kg"] = 10.0
    for placement in result["builds"][0]["layers"][0]["placements"]:
        placement["sku_id"] = "A"
    result["builds"][0]["layers"][1]["weight_kg"] = 60.0
    for placement in result["builds"][0]["layers"][1]["placements"]:
        placement["sku_id"] = "E"
    result["sku_totals"] = [
        {"sku_id": "A", "requested": 2, "placed": 2, "unplaceable": 0},
        {"sku_id": "E", "requested": 2, "placed": 2, "unplaceable": 0},
    ]
    violations = check_result(
        MixedPalletInputs.model_validate(inputs), MixedPalletResult.model_validate(result)
    )
    assert any("density" in v for v in violations)


def test_lost_case_breaks_conservation():
    bad = _del(_base_result(), "builds.0.layers.1.placements.1")
    violations = _check(_base_inputs(), bad)
    assert any("conservation" in v for v in violations)


def test_invented_case_is_reported():
    bad = _set(_base_result(), "builds.0.layers.1.placements.1.sku_id", "GHOST")
    violations = _check(_base_inputs(), bad)
    assert any("invented case" in v or "unknown sku_id" in v for v in violations)


def test_build_order_out_of_order_is_reported():
    swapped = _base_result()
    swapped["builds"][0]["layers"][0]["placements"][0]["build_order"] = 2
    swapped["builds"][0]["layers"][0]["placements"][1]["build_order"] = 1
    violations = _check(_base_inputs(), swapped)
    assert any("build_order" in v for v in violations)


def test_check_result_returns_a_list_of_strings():
    violations = _check(_base_inputs(), _base_result())
    assert isinstance(violations, list)
    assert all(isinstance(v, str) for v in violations)
