"""Pin `design_cases` output before the casedesign seam refactor (task S0,
spec §5 "Seam in casedesign"). Generates 13 `(request, result)` golden
pairs in `solver/tests/casedesign/golden/`, run serially (no executor)
against the CURRENT (pre-refactor) `design_cases`, with `meta.timings_ms`
zeroed so the files are wall-clock independent.

The 13 scenarios are the ones named in the plan's Step 1 (the brief says
"12 requests"; the named list below enumerates 13 distinct cases -- see
task-S0-report.md for this deviation): the v2 contract example; the P7
typical, range and worst-legal bench requests (request JSON copied
verbatim from `solver/tests/bench/test_bench_casedesign.py`, per the
controller note -- this script never imports the bench module); fixed
inside; fixed outside; library with 3 cases; dividers on; FOL style;
wrap style; an all-uprights cube product with counts 6-8; an
imperial-converted product; a request with `max_inside_mm` and
`max_case_gross_kg` filters.

Run with `env -u PYTHONPATH uv run python scripts/gen_seam_golden.py`.
Idempotent: running it twice yields byte-identical golden files (same
discipline as `scripts/gen_contract.py`).
"""

import copy
import json
from pathlib import Path
from typing import Any

from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.casedesign.sweep import design_cases

GOLDEN_DIR = Path(__file__).resolve().parent.parent / "solver" / "tests" / "casedesign" / "golden"

_GMA_PALLET = {
    "name": "GMA 48\u00d740 in",
    "length_mm": 1219.2,
    "width_mm": 1016.0,
    "height_mm": 152.4,
    "weight_kg": 21.8,
}

_CONSTRAINTS = {
    "max_load_height_mm": 1524.0,
    "max_gross_weight_kg": 997.9032,
    "max_overhang_mm": {"length": 0.0, "width": 0.0},
    "max_underhang_mm": {"length": None, "width": None},
    "max_layers": None,
}

# P7 bench's "worst legal" counts (solver/tests/bench/test_bench_casedesign.py
# WORST_LEGAL_COUNTS), copied verbatim per the controller note: goldens
# never import the bench module.
_WORST_LEGAL_COUNTS: list[int] = [
    60, 73, 79, 83, 89, 97, 101, 103, 107, 109, 113, 120, 127, 144, 151, 157,
    163, 167, 168, 173, 179, 180, 181, 191, 192, 193, 197, 199, 211, 216, 223,
    227, 229, 233, 239, 240, 241, 251, 252, 264, 270, 280, 288, 300, 312, 324,
    336, 360, 378, 384, 396, 400, 408, 420, 432, 440, 450, 456, 468, 480,
]  # fmt: skip


def _base() -> dict[str, Any]:
    """The Wire Format v2 contract example (docs/contract/case-design-
    request.v2.example.json), identical to `solver/tests/casedesign/
    test_sweep.py::_base`."""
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
        "pallet": dict(_GMA_PALLET),
        "constraints": dict(_CONSTRAINTS),
    }


def _p7_base(
    counts: list[int], length_mm: float, width_mm: float, height_mm: float, weight_kg: float
) -> dict:
    """P7 bench's `_request` helper, copied verbatim (all six orientations,
    board C flute, GMA pallet)."""
    upright_hwl = ["H", "W", "L"]
    return {
        "schema_version": 2,
        "mode": "case_design",
        "product": {
            "length_mm": length_mm,
            "width_mm": width_mm,
            "height_mm": height_mm,
            "weight_kg": weight_kg,
            "allowed_upright": upright_hwl,
        },
        "case": {
            "style": "rsc",
            "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
            "allowed_upright": upright_hwl,
        },
        "sizing": {"kind": "search", "counts": counts},
        "pallet": dict(_GMA_PALLET),
        "constraints": {"max_load_height_mm": 1524.0, "max_gross_weight_kg": 997.9032},
    }


def _library_case(case_id: str, name: str, basis: str, dims_mm: dict, style: str, board: dict) -> dict:
    return {
        "id": case_id,
        "name": name,
        "basis": basis,
        "dims_mm": dims_mm,
        "style": style,
        "board": board,
        "allowances": {"length_t": 2, "width_t": 2, "height_t": 4} if style == "rsc" else None,
        "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
        "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
        "rounding_mm": 1.0,
    }


def _scenarios() -> dict[str, dict[str, Any]]:
    scenarios: dict[str, dict[str, Any]] = {}

    scenarios["v2_contract_example"] = _base()

    scenarios["p7_typical"] = _p7_base([12], 100.0, 50.0, 200.0, 0.5)
    scenarios["p7_range"] = _p7_base(list(range(6, 25)), 100.0, 50.0, 200.0, 0.5)
    scenarios["p7_worst_legal"] = _p7_base(_WORST_LEGAL_COUNTS, 40.0, 30.0, 20.0, 0.05)

    fixed_inside = copy.deepcopy(_base())
    fixed_inside["sizing"] = {
        "kind": "fixed",
        "basis": "inside",
        "dims_mm": {"length": 400.0, "width": 150.0, "height": 200.0},
    }
    scenarios["fixed_inside"] = fixed_inside

    fixed_outside = copy.deepcopy(_base())
    fixed_outside["sizing"] = {
        "kind": "fixed",
        "basis": "outside",
        "dims_mm": {"length": 408.0, "width": 158.0, "height": 216.0},
    }
    scenarios["fixed_outside"] = fixed_outside

    library = copy.deepcopy(_base())
    library["sizing"] = {"kind": "library", "case_ids": ["a", "b", "c"]}
    library["library_cases"] = [
        _library_case(
            "a",
            "A",
            "inside",
            {"length": 400.0, "width": 150.0, "height": 200.0},
            "rsc",
            {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
        ),
        _library_case(
            "b",
            "B",
            "inside",
            {"length": 500.0, "width": 200.0, "height": 200.0},
            "fol",
            {"key": "b", "name": "B flute single wall", "caliper_mm": 3.0, "grammage_gsm": 468.4},
        ),
        _library_case(
            "c",
            "C",
            "outside",
            {"length": 408.0, "width": 158.0, "height": 216.0},
            "rsc",
            {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
        ),
    ]
    scenarios["library_3_cases"] = library

    dividers_on = copy.deepcopy(_base())
    dividers_on["case"]["dividers"] = {"enabled": True, "thickness_mm": 2.0, "grammage_gsm": 400.0}
    scenarios["dividers_on"] = dividers_on

    style_fol = copy.deepcopy(_base())
    style_fol["case"]["style"] = "fol"
    scenarios["style_fol"] = style_fol

    style_wrap = copy.deepcopy(_base())
    style_wrap["case"]["style"] = "wrap"
    scenarios["style_wrap"] = style_wrap

    cube = copy.deepcopy(_base())
    cube["product"]["length_mm"] = 100.0
    cube["product"]["width_mm"] = 100.0
    cube["product"]["height_mm"] = 100.0
    cube["product"]["allowed_upright"] = ["H", "W", "L"]
    cube["case"]["allowed_upright"] = ["H", "W", "L"]
    cube["sizing"] = {"kind": "search", "counts": [6, 7, 8]}
    scenarios["cube_all_uprights"] = cube

    imperial = copy.deepcopy(_base())
    # 4.0 x 2.0 x 8.0 in -> mm (25.4 mm/in), not a round mm value.
    imperial["product"]["length_mm"] = round(4.0 * 25.4, 6)
    imperial["product"]["width_mm"] = round(2.0 * 25.4, 6)
    imperial["product"]["height_mm"] = round(8.0 * 25.4, 6)
    scenarios["imperial_converted"] = imperial

    filters = copy.deepcopy(_base())
    filters["sizing"] = {"kind": "search", "counts": [6, 8, 10, 12]}
    filters["limits"]["max_inside_mm"] = {"length": 450.0, "width": 200.0, "height": None}
    filters["limits"]["max_case_gross_kg"] = 50.0
    scenarios["filters_max_inside_and_gross"] = filters

    return scenarios


def _zeroed_timings(timings_ms: dict[str, float]) -> dict[str, float]:
    return {key: 0.0 for key in timings_ms}


def _write_json(path: Path, obj: dict[str, Any]) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    for name, request in _scenarios().items():
        inputs = CaseDesignInputs.model_validate(request)
        result = design_cases(inputs).model_dump(mode="json")  # serial: no executor
        result["meta"]["timings_ms"] = _zeroed_timings(result["meta"]["timings_ms"])
        _write_json(GOLDEN_DIR / f"{name}.request.json", request)
        _write_json(GOLDEN_DIR / f"{name}.result.json", result)


if __name__ == "__main__":
    main()
