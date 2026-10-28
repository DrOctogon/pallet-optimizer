"""Tests for mixed-pallet v4 wire models and limits (task C1)."""

import copy

import pytest
from palletopt_solver.mixed.limits import MAX_TOTAL_CASES, raw_lower_bound
from palletopt_solver.mixed.models import MixedConstraints, MixedPalletInputs, MixedSku
from palletopt_solver.models import Pallet
from pydantic import ValidationError


def ok() -> dict:
    """Criterion 1's SKU A, matching the acceptance criteria's GMA pallet."""
    return {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "skus": [
            {
                "sku_id": "A",
                "name": None,
                "length_mm": 400.0,
                "width_mm": 300.0,
                "height_mm": 250.0,
                "weight_kg": 12.0,
                "qty": 60,
                "allowed_upright": ["H"],
                "max_load_on_top_kg": None,
                "top_only": False,
            }
        ],
        "pallet": {
            "name": "GMA 48x40 in",
            "length_mm": 1219.2,
            "width_mm": 1016.0,
            "height_mm": 150.0,
            "weight_kg": 25.0,
        },
        "constraints": {
            "max_load_height_mm": 1524.0,
            "max_gross_weight_kg": 1500.0,
            "min_support_frac": 0.75,
            "max_cog_offset_mm": None,
        },
    }


def _set_path(data: dict, path: str, value) -> dict:
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        key = int(key) if key.isdigit() else key
        node = node[key]
    last = keys[-1]
    last = int(last) if last.isdigit() else last
    node[last] = value
    return data


def test_valid_inputs_roundtrip():
    assert MixedPalletInputs.model_validate(ok()).model_dump(mode="json") == ok()


def test_rejects_unknown_schema_version():
    with pytest.raises(ValidationError):
        MixedPalletInputs.model_validate(ok() | {"schema_version": 1})


def test_rejects_unknown_mode():
    with pytest.raises(ValidationError):
        MixedPalletInputs.model_validate(ok() | {"mode": "pallet"})


def test_rejects_extra_field():
    bad = copy.deepcopy(ok())
    bad["skus"][0] = bad["skus"][0] | {"colour": "red"}
    with pytest.raises(ValidationError):
        MixedPalletInputs.model_validate(bad)


def test_defaults():
    constraints = MixedConstraints(max_load_height_mm=1524.0, max_gross_weight_kg=1500.0)
    assert constraints.min_support_frac == 0.75
    assert constraints.max_cog_offset_mm is None

    sku = MixedSku(sku_id="A", length_mm=400.0, width_mm=300.0, height_mm=250.0, weight_kg=12.0, qty=60)
    assert sku.allowed_upright == ["H"]
    assert sku.top_only is False
    assert sku.max_load_on_top_kg is None
    assert sku.name is None


@pytest.mark.parametrize(
    "path,value,expected_loc",
    [
        ("skus.0.sku_id", "", ("skus", 0, "sku_id")),
        ("skus.0.sku_id", "a" * 41, ("skus", 0, "sku_id")),
        ("skus.0.sku_id", "bad id!", ("skus", 0, "sku_id")),
        ("skus.0.name", "x" * 81, ("skus", 0, "name")),
        ("skus.0.length_mm", 0.999, ("skus", 0, "length_mm")),
        ("skus.0.length_mm", 20000.001, ("skus", 0, "length_mm")),
        ("skus.0.weight_kg", 0, ("skus", 0, "weight_kg")),
        ("skus.0.weight_kg", 10000.1, ("skus", 0, "weight_kg")),
        ("skus.0.qty", 0, ("skus", 0, "qty")),
        ("skus.0.qty", 20001, ("skus", 0, "qty")),
        ("skus.0.allowed_upright", [], ("skus", 0, "allowed_upright")),
        ("skus.0.allowed_upright", ["H", "H"], ("skus", 0, "allowed_upright")),
        ("skus.0.max_load_on_top_kg", -1, ("skus", 0, "max_load_on_top_kg")),
        ("constraints.max_load_height_mm", 0, ("constraints", "max_load_height_mm")),
        ("constraints.max_gross_weight_kg", 0, ("constraints", "max_gross_weight_kg")),
        ("constraints.min_support_frac", 0.49, ("constraints", "min_support_frac")),
        ("constraints.min_support_frac", 1.01, ("constraints", "min_support_frac")),
        ("constraints.max_cog_offset_mm", -0.001, ("constraints", "max_cog_offset_mm")),
        ("constraints.max_cog_offset_mm", 5000.001, ("constraints", "max_cog_offset_mm")),
    ],
)
def test_field_validation(path, value, expected_loc):
    bad = _set_path(ok(), path, value)
    with pytest.raises(ValidationError) as exc_info:
        MixedPalletInputs.model_validate(bad)

    locs = [err["loc"] for err in exc_info.value.errors()]
    assert expected_loc in locs


def test_duplicate_sku_id_loc_is_the_second_occurrence():
    bad = copy.deepcopy(ok())
    second = copy.deepcopy(bad["skus"][0])
    bad["skus"].append(second)
    with pytest.raises(ValidationError) as exc_info:
        MixedPalletInputs.model_validate(bad)
    locs = [err["loc"] for err in exc_info.value.errors()]
    assert ("skus", 1, "sku_id") in locs


def test_total_qty_over_cap():
    # A single SKU's qty is itself capped at MAX_TOTAL_CASES (the two
    # constants coincide at 20,000), so tripping the *sum* cap needs a
    # second SKU: 60 + 20,000 > 20,000 while both individual quantities
    # stay legal.
    bad = copy.deepcopy(ok())
    second = copy.deepcopy(bad["skus"][0])
    second["sku_id"] = "B"
    second["qty"] = MAX_TOTAL_CASES
    bad["skus"].append(second)
    with pytest.raises(ValidationError) as exc_info:
        MixedPalletInputs.model_validate(bad)
    locs = [err["loc"] for err in exc_info.value.errors()]
    assert ("skus",) in locs


def test_raw_bound_over_cap():
    # qty at the per-SKU cap (20,000) with a heavier case: the weight
    # bound (4,000,000 kg requested / 1,475 kg payload -> ceil 2,712)
    # exceeds MAX_PALLETS while total qty (20,000) stays at, not over,
    # MAX_TOTAL_CASES, so this isolates the raw-bound check.
    bad = _set_path(ok(), "skus.0.qty", MAX_TOTAL_CASES)
    bad = _set_path(bad, "skus.0.weight_kg", 200.0)
    with pytest.raises(ValidationError) as exc_info:
        MixedPalletInputs.model_validate(bad)
    locs = [err["loc"] for err in exc_info.value.errors()]
    assert ("skus",) in locs


def test_load_height_must_exceed_pallet_height():
    bad = _set_path(ok(), "constraints.max_load_height_mm", ok()["pallet"]["height_mm"])
    with pytest.raises(ValidationError) as exc_info:
        MixedPalletInputs.model_validate(bad)
    locs = [err["loc"] for err in exc_info.value.errors()]
    assert ("constraints", "max_load_height_mm") in locs


def test_gross_weight_must_exceed_pallet_weight():
    bad = _set_path(ok(), "constraints.max_gross_weight_kg", ok()["pallet"]["weight_kg"])
    with pytest.raises(ValidationError) as exc_info:
        MixedPalletInputs.model_validate(bad)
    locs = [err["loc"] for err in exc_info.value.errors()]
    assert ("constraints", "max_gross_weight_kg") in locs


def test_raw_lower_bound_criterion_1_worked_numbers():
    """Brief's worked example: volume 60 x 0.03 m^3 = 1.8 m^3 / (1.2192 x
    1.016 x 1.374 = 1.70201 m^3) -> ceil 2; weight 720 kg / 1475 kg
    payload -> ceil 1; raw = max(2, 1) = 2."""
    inputs = MixedPalletInputs.model_validate(ok())
    assert raw_lower_bound(inputs) == 2


def test_raw_lower_bound_weight_dominant():
    """A single heavy case: the weight bound exceeds the volume bound, so
    `raw_lower_bound` must track weight, not just volume."""
    data = _set_path(ok(), "skus.0.qty", 1)
    data = _set_path(data, "skus.0.weight_kg", 2951.0)
    inputs = MixedPalletInputs.model_validate(data)
    # volume bound: one case vs 1.70201 m^3 capacity -> ceil(0.0176) = 1
    # weight bound: 2951 kg / 1475 kg payload -> ceil(2.0007) = 3
    assert raw_lower_bound(inputs) == 3


def test_raw_lower_bound_non_positive_denominator_does_not_crash():
    """When usable height or payload is non-positive (an otherwise-invalid
    request the later height/weight cross-field rules reject), that term
    contributes 0 rather than raising ZeroDivisionError or forcing a
    sentinel through the MAX_PALLETS check."""
    zero_height = MixedPalletInputs.model_construct(
        schema_version=4,
        mode="mixed_pallet",
        skus=[MixedSku.model_validate(ok()["skus"][0])],
        pallet=Pallet.model_validate(ok()["pallet"]),
        constraints=MixedConstraints.model_validate(
            ok()["constraints"] | {"max_load_height_mm": ok()["pallet"]["height_mm"]}
        ),
    )
    assert raw_lower_bound(zero_height) == 1  # weight term only (ceil(720/1475))

    zero_payload = MixedPalletInputs.model_construct(
        schema_version=4,
        mode="mixed_pallet",
        skus=[MixedSku.model_validate(ok()["skus"][0])],
        pallet=Pallet.model_validate(ok()["pallet"]),
        constraints=MixedConstraints.model_validate(
            ok()["constraints"] | {"max_gross_weight_kg": ok()["pallet"]["weight_kg"]}
        ),
    )
    assert raw_lower_bound(zero_payload) == 2  # volume term only (ceil(1.8/1.70201))
