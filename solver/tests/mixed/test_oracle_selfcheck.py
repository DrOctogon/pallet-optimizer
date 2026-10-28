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
        # Task S9: both cases sit at (250,250) and (750,250) mm centres in
        # every layer, so the weighted CoG is (500,250) against a deck
        # centre of (500,500) -- a clean 250.0 mm offset. No limit is set
        # on `_base_inputs()`, so `cog_within_limit` is `None` (B6).
        "cog_offset_mm": 250.0,
        "cog_within_limit": None,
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
            "max_cog_offset_mm": 250.0,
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
            "max_cog_offset_mm": 0.0,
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
                "cog_offset_mm": 0.0,
                "cog_within_limit": None,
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
            "max_cog_offset_mm": 0.0,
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
                "cog_offset_mm": 0.0,
                "cog_within_limit": None,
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
            # Matches the one build's cog_offset_mm below (max over
            # builds, B6). Was a placeholder 0.0 (task S9).
            "max_cog_offset_mm": 353.6,
        },
        "builds": [
            {
                "build_id": "B1",
                "copies": 1,
                "load_height_mm": 600.0,
                "gross_weight_kg": 25.0,
                "sku_counts": [{"sku_id": "A", "cases": 5}],
                "layers": layers,
                # 5 cases stacked at (0,0), dx=dy=500 mm: CoG is (250,250)
                # against a 1000x1000 mm deck's (500,500) centre --
                # sqrt(250^2 + 250^2) = 353.6 mm. No limit is set, so
                # `cog_within_limit` is `None` (B6). Was a placeholder
                # 0.0 (task S9); task T2's oracle self-check caught the
                # mismatch via `test_crush_at_exact_limit_through_five_layers_is_not_reported`'s
                # own `violations == []` assertion.
                "cog_offset_mm": 353.6,
                "cog_within_limit": None,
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


# --- Phase 4.1 load balance (task T2, spec §2 B1-B6) -----------------------
#
# `_base_result()`'s two cases per layer sit at x-centres 250/750 mm (x
# averages to the deck's own 500 mm centre) and y-centre 250 mm each (the
# deck's y-centre is 500 mm) -- a clean, hand-checkable 250.0 mm offset,
# used as the "valid" fixture below. A dedicated three-layer fixture
# produces the adversarial case the task brief calls for: within the
# limit at the top, but not at an intermediate bottom-up prefix.


def _three_layer_balance_inputs() -> dict:
    """Same SKU/pallet shape as `_base_inputs()`, qty 6 (three layers of
    two cases), with the load-height/gross-weight headroom a 3-layer,
    80 kg stack needs (the support-fraction mismatch between layer 1 and
    layer 2 below is intentional and unrelated to balance -- this fixture
    exists only to exercise `_check_balance`, not every other check)."""
    data = _base_inputs()
    data["skus"][0]["qty"] = 6
    data["constraints"]["max_load_height_mm"] = 1000.0
    data["constraints"]["max_gross_weight_kg"] = 200.0
    return data


def _three_layer_balance_result(*, cog_offset_mm: float, cog_within_limit: bool | None) -> dict:
    """Three layers of SKU A: layer 0 and layer 1 both place their two
    cases at (0,0) and (500,0) (identical, fully flush-supported); layer
    2 places its two cases at (0,500) and (500,500).

    Bottom-up prefix CoG offsets from the 1000x1000 mm deck's (500,500)
    centre, hand-computed (B1/B4, µm/mg exact, see the task report for
    the full derivation):
      - after layer 0 (not checked -- B3 exempts a single layer): 250 mm
      - after layer 1 (2 layers): still 250 mm (identical to layer 0)
      - after layer 2 (3 layers, the full/top stack): ~83.3 mm

    So a 100 mm limit is violated at the 2-layer prefix but satisfied at
    the top -- the "within at the top, not at an intermediate prefix"
    adversarial case the task brief asks for.
    """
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
    layer2 = {
        "index": 2,
        "kind": "full",
        "z_mm": 400.0,
        "height_mm": 200.0,
        "weight_kg": 20.0,
        "placements": [
            _placement("A", 0.0, 500.0, 400.0, 5),
            _placement("A", 500.0, 500.0, 400.0, 6),
        ],
    }
    build = {
        "build_id": "B1",
        "copies": 1,
        "load_height_mm": 700.0,
        "gross_weight_kg": 80.0,
        "sku_counts": [{"sku_id": "A", "cases": 6}],
        "layers": [layer0, layer1, layer2],
        "cog_offset_mm": cog_offset_mm,
        "cog_within_limit": cog_within_limit,
    }
    return {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "summary": {
            "pallets": 1,
            "builds": 1,
            "cases": 6,
            "lower_bound": {"volume": 1, "weight": 1, "value": 1},
            "volume_used_frac": 0.6,
            "full_layers": 3,
            "mixed_layers": 0,
            "strategy": "separate",
            "plan": "separate",
            "top_only_pallets": 0,
            "max_cog_offset_mm": cog_offset_mm,
        },
        "builds": [build],
        "sku_totals": [{"sku_id": "A", "requested": 6, "placed": 6, "unplaceable": 0}],
        "unplaceable": [],
        "meta": {
            "timings_ms": {},
            "pool_degraded": False,
            "plans_tried": [{"plan": "separate", "pallets": 1, "abandoned": False}],
        },
    }


def test_balance_valid_two_layer_result_is_clean():
    """Happy path: `_base_result()`'s 250.0 mm offset, no limit set,
    `cog_within_limit` null (B5) -- this is already `test_valid_result_has_no_violations`,
    repeated here with an explicit name for the balance block."""
    assert _check(_base_inputs(), _base_result()) == []


def test_balance_cog_offset_mismatch_is_reported():
    bad = _set(_base_result(), "builds.0.cog_offset_mm", 10.0)
    violations = _check(_base_inputs(), bad)
    assert any("cog_offset_mm" in v and "10.000" in v for v in violations)


def test_balance_no_limit_requires_null_within_limit():
    """B5: with no limit set, `cog_within_limit` must be null, never a bool."""
    bad = _set(_base_result(), "builds.0.cog_within_limit", True)
    violations = _check(_base_inputs(), bad)
    assert any("cog_within_limit" in v and "null" in v for v in violations)


def test_balance_two_layer_within_limit_is_clean():
    """A limit comfortably above the fixture's 250 mm offset: both
    layers' prefixes are within it, `cog_within_limit` true."""
    inputs = _set(_base_inputs(), "constraints.max_cog_offset_mm", 300.0)
    result = _set(_base_result(), "builds.0.cog_within_limit", True)
    result = _set(result, "summary.max_cog_offset_mm", 250.0)
    assert _check(inputs, result) == []


def test_balance_exactly_on_limit_is_within():
    """B4: the within-limit test is `<=`, not `<` -- a limit set to
    exactly the fixture's 250.0 mm offset must still be reported as
    within limit, not over it."""
    inputs = _set(_base_inputs(), "constraints.max_cog_offset_mm", 250.0)
    result = _set(_base_result(), "builds.0.cog_within_limit", True)
    result = _set(result, "summary.max_cog_offset_mm", 250.0)
    assert _check(inputs, result) == []


def test_balance_two_layer_over_limit_mismatch_is_reported():
    """The same 250 mm, 2-layer fixture against a 100 mm limit: the
    (only) prefix check -- after the 2nd layer -- fails, so
    `cog_within_limit` must be false; a wire value of true is a bug."""
    inputs = _set(_base_inputs(), "constraints.max_cog_offset_mm", 100.0)
    result = _set(_base_result(), "builds.0.cog_within_limit", True)
    result = _set(result, "summary.max_cog_offset_mm", 250.0)
    violations = _check(inputs, result)
    assert any("over the 100.000 mm limit" in v for v in violations)
    assert any("cog_within_limit" in v and "expected False" in v for v in violations)


def test_balance_single_layer_over_limit_is_not_flagged():
    """B5: a one-layer build over the limit is still built, and its own
    `cog_within_limit: false` is correct, not a violation -- `can_add`
    never checks balance on an empty pallet, so a single layer is never
    rejected for leaning."""
    inputs = _set(_base_inputs(), "constraints.max_cog_offset_mm", 100.0)
    inputs = _set(inputs, "skus.0.qty", 2)
    result = _del(_base_result(), "builds.0.layers.1")
    result = _set(result, "builds.0.load_height_mm", 300.0)
    result = _set(result, "builds.0.gross_weight_kg", 40.0)
    result = _set(result, "builds.0.sku_counts.0.cases", 2)
    result = _set(result, "sku_totals.0.requested", 2)
    result = _set(result, "sku_totals.0.placed", 2)
    result = _set(result, "summary.cases", 2)
    result = _set(result, "builds.0.cog_within_limit", False)
    result = _set(result, "summary.max_cog_offset_mm", 250.0)
    assert _check(inputs, result) == []


def test_balance_single_layer_within_limit_mismatch_is_reported():
    """The same single layer, but with a limit it actually satisfies: a
    wire `cog_within_limit: false` is now wrong and must be reported."""
    inputs = _set(_base_inputs(), "constraints.max_cog_offset_mm", 300.0)
    inputs = _set(inputs, "skus.0.qty", 2)
    result = _del(_base_result(), "builds.0.layers.1")
    result = _set(result, "builds.0.load_height_mm", 300.0)
    result = _set(result, "builds.0.gross_weight_kg", 40.0)
    result = _set(result, "builds.0.sku_counts.0.cases", 2)
    result = _set(result, "sku_totals.0.requested", 2)
    result = _set(result, "sku_totals.0.placed", 2)
    result = _set(result, "summary.cases", 2)
    result = _set(result, "builds.0.cog_within_limit", False)
    result = _set(result, "summary.max_cog_offset_mm", 250.0)
    violations = _check(inputs, result)
    assert any("cog_within_limit" in v and "expected True" in v for v in violations)


def test_balance_intermediate_prefix_over_limit_but_top_within_is_reported():
    """Adversarial case from the task brief: within the limit at the top
    (83.3 mm after 3 layers) but not at an intermediate prefix (250 mm
    after 2 layers) -- `cog_within_limit` correctly false (B3: every
    addition is checked, so one failing prefix makes the whole build
    over limit even though the final stack recovers)."""
    inputs = _set(_three_layer_balance_inputs(), "constraints.max_cog_offset_mm", 100.0)
    result = _three_layer_balance_result(cog_offset_mm=83.3, cog_within_limit=False)
    violations = _check(inputs, result)
    assert any("layer 1 (of 3 layers" in v and "over the 100.000 mm limit" in v for v in violations)
    assert not any("layer 2 (of 3 layers" in v and "over the" in v for v in violations)


def test_balance_cog_within_limit_mismatch_for_multi_layer_prefix_failure_is_reported():
    """Same adversarial stack, but the wire data wrongly claims
    `cog_within_limit: true` despite the intermediate-prefix failure."""
    inputs = _set(_three_layer_balance_inputs(), "constraints.max_cog_offset_mm", 100.0)
    result = _three_layer_balance_result(cog_offset_mm=83.3, cog_within_limit=True)
    violations = _check(inputs, result)
    assert any("cog_within_limit" in v and "expected False" in v for v in violations)


def test_balance_three_layer_within_limit_at_every_prefix_is_clean():
    """The same geometry against a limit loose enough (260 mm) that both
    checked prefixes (250 mm, then 83.3 mm) pass -- `cog_within_limit`
    true and no balance violations (layer 2 is deliberately not flush-
    supported by layer 1 in this fixture -- see its docstring -- so an
    unrelated support violation is expected and ignored here; this test
    only checks the balance machinery)."""
    inputs = _set(_three_layer_balance_inputs(), "constraints.max_cog_offset_mm", 260.0)
    result = _three_layer_balance_result(cog_offset_mm=83.3, cog_within_limit=True)
    violations = _check(inputs, result)
    balance_keywords = ("cog_offset_mm", "cog_within_limit", "mm limit (B3)")
    balance_violations = [v for v in violations if any(kw in v for kw in balance_keywords)]
    assert balance_violations == []


def test_balance_summary_max_matches_two_builds():
    """Two builds, offsets 250.0 and 0.0 mm: the summary's
    `max_cog_offset_mm` must be the larger (250.0), independently
    recomputed from the builds' own `cog_offset_mm` fields, not trusted
    from the summary itself."""
    inputs = _base_inputs()
    inputs["skus"][0]["qty"] = 8
    centred_build = {
        "build_id": "B2",
        "copies": 1,
        "load_height_mm": 500.0,
        "gross_weight_kg": 60.0,
        "sku_counts": [{"sku_id": "A", "cases": 4}],
        "layers": [
            {
                "index": 0,
                "kind": "full",
                "z_mm": 0.0,
                "height_mm": 200.0,
                "weight_kg": 20.0,
                "placements": [
                    _placement("A", 0.0, 0.0, 0.0, 1),
                    _placement("A", 500.0, 500.0, 0.0, 2),
                ],
            },
            {
                "index": 1,
                "kind": "full",
                "z_mm": 200.0,
                "height_mm": 200.0,
                "weight_kg": 20.0,
                "placements": [
                    _placement("A", 0.0, 0.0, 200.0, 3),
                    _placement("A", 500.0, 500.0, 200.0, 4),
                ],
            },
        ],
        "cog_offset_mm": 0.0,
        "cog_within_limit": None,
    }
    result = _base_result()
    result["builds"].append(centred_build)
    result["summary"]["cases"] = 8
    result["summary"]["max_cog_offset_mm"] = 250.0
    result["sku_totals"][0]["requested"] = 8
    result["sku_totals"][0]["placed"] = 8
    violations = _check(inputs, result)
    assert violations == []


def test_balance_summary_max_mismatch_is_reported():
    """Same two builds, but the summary reports the smaller build's
    offset instead of the maximum -- must be caught."""
    inputs = _base_inputs()
    inputs["skus"][0]["qty"] = 8
    centred_build = {
        "build_id": "B2",
        "copies": 1,
        "load_height_mm": 500.0,
        "gross_weight_kg": 60.0,
        "sku_counts": [{"sku_id": "A", "cases": 4}],
        "layers": [
            {
                "index": 0,
                "kind": "full",
                "z_mm": 0.0,
                "height_mm": 200.0,
                "weight_kg": 20.0,
                "placements": [
                    _placement("A", 0.0, 0.0, 0.0, 1),
                    _placement("A", 500.0, 500.0, 0.0, 2),
                ],
            },
            {
                "index": 1,
                "kind": "full",
                "z_mm": 200.0,
                "height_mm": 200.0,
                "weight_kg": 20.0,
                "placements": [
                    _placement("A", 0.0, 0.0, 200.0, 3),
                    _placement("A", 500.0, 500.0, 200.0, 4),
                ],
            },
        ],
        "cog_offset_mm": 0.0,
        "cog_within_limit": None,
    }
    result = _base_result()
    result["builds"].append(centred_build)
    result["summary"]["cases"] = 8
    result["summary"]["max_cog_offset_mm"] = 0.0  # wrong: should be 250.0 (B1's offset)
    result["sku_totals"][0]["requested"] = 8
    result["sku_totals"][0]["placed"] = 8
    violations = _check(inputs, result)
    assert any("summary: max_cog_offset_mm" in v for v in violations)


def test_zero_weight_prefix_has_zero_offset_and_is_always_within_limit():
    """B1's degenerate case ("a build with no placements has offset 0")
    applies to any zero-weight stack, not just an empty build -- but
    `MixedSku.weight_kg` is `gt=0`, so a real zero-weight case can't be
    constructed through the public wire models. Exercised directly on
    the oracle's own moment/limit helpers instead (white-box, same file
    that owns them)."""
    from mixed.oracle import _recompute_cog_offset_mm, _within_cog_limit

    deck_l = deck_w = 1_000_000  # 1000 mm deck, µm
    assert _recompute_cog_offset_mm(0, 0, 0, deck_l, deck_w) == 0.0
    assert _within_cog_limit(0, 0, 0, deck_l, deck_w, limit_um=0) is True
