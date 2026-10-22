"""Generate the v1 solve contract example files (docs/contract/).

Builds the Wire Format `Inputs` example (design spec Wire Format section,
global-constraints.md: GMA 48x40 preset pallet, the criterion-1 starter
case, imperial defaults), solves it via `palletopt_solver.solve` directly
(no import from `palletopt_api` — the contract must stand on the solver
alone), and writes both the request and the result (with
`meta.timings_ms` zeroed so the committed file is wall-clock independent)
as pretty JSON.

Run with `env -u PYTHONPATH uv run python scripts/gen_contract.py`.
Idempotent: running it twice yields byte-identical output files.
"""

import json
from pathlib import Path
from typing import Any

from palletopt_solver import Inputs, solve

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

CONTRACT_DIR = Path(__file__).resolve().parent.parent / "docs" / "contract"
REQUEST_PATH = CONTRACT_DIR / "solve-request.v1.example.json"
RESULT_PATH = CONTRACT_DIR / "solve-result.v1.example.json"


def _write_json(path: Path, obj: dict[str, Any]) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    inputs = Inputs.model_validate(REQUEST)
    result = solve(inputs).model_dump(mode="json")
    result["meta"]["timings_ms"] = {"total": 0.0}

    CONTRACT_DIR.mkdir(parents=True, exist_ok=True)
    _write_json(REQUEST_PATH, REQUEST)
    _write_json(RESULT_PATH, result)


if __name__ == "__main__":
    main()
