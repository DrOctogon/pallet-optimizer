"""Shared pytest helpers for the pipeline test suite (task 10 brief).

`make_inputs` and `c2` are plain functions (not fixtures): tests call them
directly, e.g. `solve(make_inputs())`. Import them with
`from conftest import make_inputs, c2`.
"""

import copy

from palletopt_solver import Inputs

# Criterion-1 defaults (task-10-brief.md): GMA 48x40 in pallet,
# 16x12x10 in / 9.97903214 kg starter case, upright H only.
_DEFAULT: dict = {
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
        "name": "GMA 48x40 in",
        "length_mm": 1219.2,
        "width_mm": 1016.0,
        "height_mm": 152.4,
        "weight_kg": 21.77243376,
    },
    "constraints": {
        "max_load_height_mm": 1524.0,
        "max_gross_weight_kg": 997.9032,
        "max_overhang_mm": {"length": 0.0, "width": 0.0},
        "max_underhang_mm": {"length": None, "width": None},
        "max_layers": None,
    },
}


def make_inputs(**overrides: object) -> Inputs:
    """The criterion-1 default `Inputs`, with `overrides` applied by dotted
    path (e.g. `make_inputs(**{"case.allowed_upright": ["H", "W", "L"]})`)."""
    data = copy.deepcopy(_DEFAULT)
    for dotted_key, value in overrides.items():
        *path, leaf = dotted_key.split(".")
        node = data
        for part in path:
            node = node[part]
        node[leaf] = value
    return Inputs.model_validate(data)


def c2(L: float, W: float, a: float, b: float) -> Inputs:
    """The criterion-2 construction shared by `test_criterion2` and
    `test_exact_phase_flag`: pallet L x W mm, pallet height 1, case a x b x
    1 mm, weight 0.001 kg, max_load_height 2 mm, rest defaults."""
    return make_inputs(
        **{
            "pallet.length_mm": L,
            "pallet.width_mm": W,
            "case.length_mm": a,
            "case.width_mm": b,
            "case.height_mm": 1,
            "pallet.height_mm": 1,
            "constraints.max_load_height_mm": 2,
            "case.weight_kg": 0.001,
        }
    )
