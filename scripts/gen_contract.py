"""Generate the v1 and v2 solve contract example files (docs/contract/).

v1: builds the Wire Format `Inputs` example (design spec Wire Format
section, global-constraints.md: GMA 48x40 preset pallet, the criterion-1
starter case, imperial defaults), solves it via `palletopt_solver.solve`
directly (no import from `palletopt_api` — the contract must stand on the
solver alone), and writes both the request and the result (with
`meta.timings_ms` zeroed so the committed file is wall-clock independent)
as pretty JSON.

v2 (task P8): builds the Wire Format v2 `CaseDesignInputs` example (spec
§1 criteria 1/2's worked example: product 100x50x200mm H-only, RSC on
board C, GMA 48x40 in pallet, search count 12 — the same request as
`solver/tests/casedesign/test_sweep.py::_base` and
`api/tests/test_casedesign_api.py::_case_design_request`), runs it
through `design_cases` directly (no process pool — a pool is the API's
concern, not the contract's), and writes the request, the result (with
`meta.timings_ms` zeroed) and the catalog (`BOARDS` + `CASE_PRESETS`) as
pretty JSON.

Run with `env -u PYTHONPATH uv run python scripts/gen_contract.py`.
Idempotent: running it twice yields byte-identical output files (both v1
and v2).
"""

import json
from pathlib import Path
from typing import Any

from palletopt_solver import Inputs, solve
from palletopt_solver.casedesign import design_cases
from palletopt_solver.casedesign.catalog import BOARDS, CASE_PRESETS
from palletopt_solver.casedesign.models import CaseDesignInputs

REQUEST: dict[str, Any] = {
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
        "name": "GMA 48\u00d740 in",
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

REQUEST_V2: dict[str, Any] = {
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
    "pallet": {
        "name": "GMA 48\u00d740 in",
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

CONTRACT_DIR = Path(__file__).resolve().parent.parent / "docs" / "contract"
REQUEST_PATH = CONTRACT_DIR / "solve-request.v1.example.json"
RESULT_PATH = CONTRACT_DIR / "solve-result.v1.example.json"
REQUEST_V2_PATH = CONTRACT_DIR / "case-design-request.v2.example.json"
RESULT_V2_PATH = CONTRACT_DIR / "case-design-result.v2.example.json"
CATALOG_V2_PATH = CONTRACT_DIR / "catalog.v2.json"


def _write_json(path: Path, obj: dict[str, Any]) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _zeroed_timings(timings_ms: dict[str, float]) -> dict[str, float]:
    return {key: 0.0 for key in timings_ms}


def main() -> None:
    inputs = Inputs.model_validate(REQUEST)
    result = solve(inputs).model_dump(mode="json")
    result["meta"]["timings_ms"] = {"total": 0.0}

    case_inputs = CaseDesignInputs.model_validate(REQUEST_V2)
    case_result = design_cases(case_inputs).model_dump(mode="json")
    case_result["meta"]["timings_ms"] = _zeroed_timings(case_result["meta"]["timings_ms"])

    catalog_v2 = {
        "boards": [board.model_dump(mode="json") for board in BOARDS],
        "presets": [preset.model_dump(mode="json") for preset in CASE_PRESETS],
    }

    CONTRACT_DIR.mkdir(parents=True, exist_ok=True)
    _write_json(REQUEST_PATH, REQUEST)
    _write_json(RESULT_PATH, result)
    _write_json(REQUEST_V2_PATH, REQUEST_V2)
    _write_json(RESULT_V2_PATH, case_result)
    _write_json(CATALOG_V2_PATH, catalog_v2)


if __name__ == "__main__":
    main()
