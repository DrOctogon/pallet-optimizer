"""Tests for `limits.py` (task F-A, spec §4.3 amendment): exact boundary
tests for each problem-size limit, the pure `check_problem_size` function,
and the `models.Case` `ge=1` mm floor's interaction with it.

Boundary constructions use a square footprint (`a == b == s`) so
`raster_points`' single-generator path gives an *exact* count (`D // s +
1`, no floor-division surprises) and `(Lc * Wc) // (a * a)` factors
exactly when `Lc = s*m, Wc = s*n` for integers `m, n` -- so every
boundary below is hit on the nose, not "close to."
"""

import copy

import pytest
from palletopt_solver import Inputs
from palletopt_solver.limits import (
    MAX_CASES_PER_LAYER,
    MAX_CASES_PER_PALLET,
    MAX_RASTER_POINTS_PER_AXIS,
    check_problem_size,
)
from pydantic import ValidationError


def _base() -> dict:
    return {
        "schema_version": 1,
        "mode": "single_sku_case",
        "case": {
            "id": None,
            "length_mm": 100.0,
            "width_mm": 100.0,
            "height_mm": 1.0,
            "weight_kg": 0.001,
            "allowed_upright": ["H"],
        },
        "pallet": {
            "name": "test",
            "length_mm": 100.0,
            "width_mm": 100.0,
            "height_mm": 1.0,
            "weight_kg": 0.1,
        },
        "constraints": {
            "max_load_height_mm": 2.0,
            "max_gross_weight_kg": 1_000_000.0,
            "max_overhang_mm": {"length": 0.0, "width": 0.0},
            "max_underhang_mm": {"length": None, "width": None},
            "max_layers": None,
        },
    }


def _set(data: dict, path: str, value) -> dict:
    data = copy.deepcopy(data)
    node = data
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value
    return data


def _case_violation_message(exc: ValidationError) -> str:
    errors = exc.errors()
    assert len(errors) == 1
    err = errors[0]
    assert err["loc"] == ("case",)
    return str(err["ctx"]["error"])


# --- per-layer cap (square footprint, Lc = s*m, Wc = s*n, m*n = target) ---


def _square_layer_inputs(m: int, n: int, s_mm: float = 10.0) -> dict:
    data = _base()
    data = _set(data, "case.length_mm", s_mm)
    data = _set(data, "case.width_mm", s_mm)
    data = _set(data, "pallet.length_mm", s_mm * m)
    data = _set(data, "pallet.width_mm", s_mm * n)
    data = _set(data, "constraints.max_load_height_mm", data["pallet"]["height_mm"] + 1.0)
    return data


def test_per_layer_cap_at_boundary_is_valid():
    # 30 * 40 == MAX_CASES_PER_LAYER (1200): exact factor pair.
    assert 30 * 40 == MAX_CASES_PER_LAYER
    data = _square_layer_inputs(30, 40)
    inputs = Inputs.model_validate(data)  # must not raise
    assert check_problem_size(inputs) == []


def test_per_layer_cap_plus_one_is_rejected():
    # MAX_CASES_PER_LAYER + 1 (1201) is prime, so m=1, n=1201.
    target = MAX_CASES_PER_LAYER + 1
    data = _square_layer_inputs(1, target)
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(data)
    message = _case_violation_message(exc_info.value)
    assert f"the limit is {MAX_CASES_PER_LAYER:,}" in message
    assert "upright" in message  # H's "web word"


# --- per-pallet cap (per_layer=1000 * layers=50 == MAX_CASES_PER_PALLET) --


def _per_pallet_inputs(per_layer: int, layers: int, m: int, n: int, s_mm: float = 10.0) -> dict:
    assert m * n == per_layer
    data = _base()
    data = _set(data, "case.length_mm", s_mm)
    data = _set(data, "case.width_mm", s_mm)
    data = _set(data, "case.height_mm", 1.0)
    data = _set(data, "pallet.length_mm", s_mm * m)
    data = _set(data, "pallet.width_mm", s_mm * n)
    data = _set(data, "pallet.height_mm", 1.0)
    data = _set(data, "constraints.max_load_height_mm", 1.0 + layers * 1.0)
    return data


def test_per_pallet_cap_at_boundary_is_valid():
    assert 1000 * 50 == MAX_CASES_PER_PALLET
    data = _per_pallet_inputs(per_layer=1000, layers=50, m=25, n=40)
    inputs = Inputs.model_validate(data)  # must not raise
    assert check_problem_size(inputs) == []


def test_per_pallet_cap_plus_one_is_rejected():
    target = MAX_CASES_PER_PALLET + 1
    # 50001 = 3 * 16667; per_layer=3 keeps layers (16667) within the
    # 20000mm pallet-height ceiling (1mm pallet + 16667mm of layers).
    assert 3 * 16667 == target
    data = _per_pallet_inputs(per_layer=3, layers=16667, m=1, n=3)
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(data)
    message = _case_violation_message(exc_info.value)
    assert f"the limit is {MAX_CASES_PER_PALLET:,}" in message
    assert "per pallet" in message


# --- raster-points-per-axis cap (coprime-in-mm footprint, gcd-bound path) -


def _raster_inputs(D_mm: int, a_mm: float = 13.0, b_mm: float = 17.0) -> dict:
    """Container `D_mm x b_mm`, footprint `a_mm x b_mm` (coprime in mm, so
    `gcd` in micrometres is exactly 1mm): the raster-point estimate on
    the long axis is exactly `D_mm + 1` via the gcd-bound term (verified
    the product-bound term stays far larger for these magnitudes, so the
    `min(...)` picks the gcd bound every time here)."""
    data = _base()
    data = _set(data, "case.length_mm", a_mm)
    data = _set(data, "case.width_mm", b_mm)
    data = _set(data, "pallet.length_mm", float(D_mm))
    data = _set(data, "pallet.width_mm", b_mm)
    data = _set(data, "constraints.max_load_height_mm", data["pallet"]["height_mm"] + 1.0)
    return data


def test_raster_cap_at_boundary_is_valid():
    data = _raster_inputs(D_mm=MAX_RASTER_POINTS_PER_AXIS - 1)
    inputs = Inputs.model_validate(data)  # must not raise
    assert check_problem_size(inputs) == []


def test_raster_cap_plus_one_is_rejected():
    data = _raster_inputs(D_mm=MAX_RASTER_POINTS_PER_AXIS)
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(data)
    message = _case_violation_message(exc_info.value)
    assert f"the limit is {MAX_RASTER_POINTS_PER_AXIS:,}" in message


# --- the ge=1 mm floor closes the a==0 infinite-loop case fast -----------


def test_submm_case_rejected_fast_by_ge1_floor():
    """The original whole-branch-review repro: `length_mm = 0.0001` (> 0,
    so it passed the old `gt=0` bound) quantizes to `a == 0` micrometres,
    which hangs `raster.raster_points`' loop forever. `ge=1` rejects it
    at the field-validation stage, before `check_problem_size` (or the
    solver) ever runs -- this is a model-validation error, not a size-
    limit error, so it does not go through `check_problem_size` at all.
    """
    data = _base()
    data = _set(data, "case.length_mm", 0.0001)
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(data)
    locs = [tuple(err["loc"]) for err in exc_info.value.errors()]
    assert ("case", "length_mm") in locs


# --- upright naming ("the web's words") -----------------------------------


@pytest.mark.parametrize(
    "allowed,phrase",
    [(["H"], "upright"), (["W"], "on its side"), (["L"], "on its end")],
)
def test_violation_message_names_the_upright_with_webs_words(allowed, phrase):
    target = MAX_CASES_PER_LAYER + 1
    data = _square_layer_inputs(1, target)
    data = _set(data, "case.allowed_upright", allowed)
    with pytest.raises(ValidationError) as exc_info:
        Inputs.model_validate(data)
    message = _case_violation_message(exc_info.value)
    assert phrase in message


# --- check_problem_size is a pure function --------------------------------


def test_check_problem_size_is_pure_and_side_effect_free():
    data = _square_layer_inputs(30, 40)
    inputs = Inputs.model_validate(data)
    first = check_problem_size(inputs)
    second = check_problem_size(inputs)
    assert first == second == []
