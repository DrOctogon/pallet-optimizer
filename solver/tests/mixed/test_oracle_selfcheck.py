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


def test_crush_tolerance_scales_with_layers_above_not_case_count():
    """R12: tolerance is `limit + layers above this case's layer` mg, never
    a flat `max(n_cases, 1)` mg budget -- this exact 3-case, 1-layer-above
    repro (limit 0, real load 3 mg) was masked by the old flat tolerance."""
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
            "max_load_on_top_kg": 0.0,
            "top_only": False,
        },
        {
            "sku_id": "Z",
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
            "sku_id": "B",
            "name": None,
            "length_mm": 500.0,
            "width_mm": 500.0,
            "height_mm": 200.0,
            "weight_kg": 0.000003,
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
                "load_height_mm": 500.0,
                "gross_weight_kg": 40.000003,
                "sku_counts": [
                    {"sku_id": "A", "cases": 1},
                    {"sku_id": "Z", "cases": 1},
                    {"sku_id": "B", "cases": 1},
                ],
                "layers": [
                    {
                        "index": 0,
                        "kind": "mixed",
                        "z_mm": 0.0,
                        "height_mm": 200.0,
                        "weight_kg": 20.0,
                        "placements": [
                            _placement("A", 0.0, 0.0, 0.0, 1),
                            _placement("Z", 500.0, 0.0, 0.0, 2),
                        ],
                    },
                    {
                        "index": 1,
                        "kind": "mixed",
                        "z_mm": 200.0,
                        "height_mm": 200.0,
                        "weight_kg": 0.000003,
                        "placements": [
                            _placement("B", 0.0, 0.0, 200.0, 3),
                        ],
                    },
                ],
            }
        ],
        "sku_totals": [
            {"sku_id": "A", "requested": 1, "placed": 1, "unplaceable": 0},
            {"sku_id": "Z", "requested": 1, "placed": 1, "unplaceable": 0},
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
    assert any("max_load_on_top_kg" in v for v in violations)


def test_crush_at_exact_limit_through_five_layers_is_not_reported():
    """R12: a bottom case whose real top-down crush load lands exactly on
    its declared limit must stay unreported through a tall single-column
    stack (tolerance is a small per-layer margin, not a reason to miss a
    real excess, nor to flag an exact match)."""
    inputs = {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "skus": [
            {
                "sku_id": "A",
                "name": None,
                "length_mm": 500.0,
                "width_mm": 500.0,
                "height_mm": 100.0,
                "weight_kg": 1.0,
                "qty": 5,
                "allowed_upright": ["H"],
                "max_load_on_top_kg": 4.0,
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
    layers = [
        {
            "index": li,
            "kind": "full",
            "z_mm": float(li * 100),
            "height_mm": 100.0,
            "weight_kg": 1.0,
            "placements": [
                {
                    "sku_id": "A",
                    "x_mm": 0.0,
                    "y_mm": 0.0,
                    "z_mm": float(li * 100),
                    "dx_mm": 500.0,
                    "dy_mm": 500.0,
                    "dz_mm": 100.0,
                    "upright": "H",
                    "build_order": li + 1,
                }
            ],
        }
        for li in range(5)
    ]
    result = {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "summary": {
            "pallets": 1,
            "builds": 1,
            "cases": 5,
            "lower_bound": {"volume": 1, "weight": 1, "value": 1},
            "volume_used_frac": 0.5,
            "full_layers": 5,
            "mixed_layers": 0,
            "strategy": "separate",
            "plan": "separate",
            "top_only_pallets": 0,
        },
        "builds": [
            {
                "build_id": "B1",
                "copies": 1,
                "load_height_mm": 600.0,
                "gross_weight_kg": 25.0,
                "sku_counts": [{"sku_id": "A", "cases": 5}],
                "layers": layers,
            }
        ],
        "sku_totals": [{"sku_id": "A", "requested": 5, "placed": 5, "unplaceable": 0}],
        "unplaceable": [],
        "meta": {
            "timings_ms": {},
            "pool_degraded": False,
            "plans_tried": [{"plan": "separate", "pallets": 1, "abandoned": False}],
        },
    }
    assert _check(inputs, result) == []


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


def test_layer_z_mm_mismatch_with_cumulative_height_is_reported():
    """R13: layer z_mm must equal the sum of the heights of the layers
    below (±1 µm) -- this is what catches a mis-stacked cumulative z that
    would otherwise make layers collide in 3-D without any within-layer
    overlap to flag it."""
    bad = _set(_base_result(), "builds.0.layers.1.z_mm", 999.0)
    violations = _check(_base_inputs(), bad)
    assert any("z_mm" in v and "cumulative" in v for v in violations)


def test_placement_z_mm_mismatch_with_layer_z_mm_is_reported():
    """R13: every placement's z_mm must equal its own layer's z_mm."""
    bad = _set(_base_result(), "builds.0.layers.0.placements.0.z_mm", 50.0)
    violations = _check(_base_inputs(), bad)
    assert any("does not match its layer's z_mm" in v for v in violations)


def test_placement_dz_mm_exceeding_layer_height_mm_is_reported():
    """R13: dz_mm <= the layer's height_mm for every placement."""
    bad = _set(_base_result(), "builds.0.layers.0.placements.0.dz_mm", 250.0)
    violations = _check(_base_inputs(), bad)
    assert any("exceeds its layer's height_mm" in v for v in violations)


def test_layer_height_mm_mismatch_with_recomputed_height_is_reported():
    """R13: layer height_mm must equal the tallest placement's dz_mm."""
    bad = _set(_base_result(), "builds.0.layers.0.height_mm", 999.0)
    violations = _check(_base_inputs(), bad)
    assert any("does not match the tallest placement dz_mm" in v for v in violations)


def test_build_load_height_mm_mismatch_with_recomputed_total_is_reported():
    """R13: build load_height_mm must equal pallet height + sum of layer
    heights."""
    bad = _set(_base_result(), "builds.0.load_height_mm", 999.0)
    violations = _check(_base_inputs(), bad)
    assert any("wire load_height_mm" in v for v in violations)


def test_check_result_returns_a_list_of_strings():
    violations = _check(_base_inputs(), _base_result())
    assert isinstance(violations, list)
    assert all(isinstance(v, str) for v in violations)
