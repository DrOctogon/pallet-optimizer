"""Generate the v1, v2 and v3 solve contract example files (docs/contract/).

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

v3 (task A1): builds the Wire Format v3 `CaseDesignInputsV3` example
(design spec §1 criterion 1's product, 100x50x200mm, H-only, with a
Designed inner `units_per_inner=[6]` and case Search `counts=[4]` — the
same request as `solver/tests/innerdesign/test_oracles.py::_base_designed`),
runs it through `design_cases_v3` directly, and writes the request and
result (`meta.timings_ms` zeroed).

Vehicle v1 (task A1): builds the `VehicleLoadInputs` example (design spec
§6.1-6.2: the GMA starter load — spec §9's pallet-tool starter case, 50
per GMA pallet, 1219.2x1016.0x1524.0mm, 520.72 kg gross, the same load as
`api/tests/test_vehicle_api.py::_starter_load_body` — plus a second
Euro-pallet load, `EUR1` footprint 1200x800mm, the same footprint constant
as `solver/tests/vehicle/test_load.py`), both carried in one `iso-40`
40' container request so the example's `loads`/`layouts` plurality is
exercised, runs it through `load_vehicle` directly, and writes the
request and result (`meta.timings_ms` zeroed).

`catalog.v3.json` (task A1): `PAPERBOARDS` + inner-style label/description
(mirrors `GET /api/paperboards`, task A2) + `VEHICLE_PRESETS`, as
`{"paperboards", "styles", "vehicles"}`.

v4 (task A1): builds the Wire Format v4 `MixedPalletInputs` example
(design spec criterion 3/11's three SKUs: X 400x300x250mm 10kg qty4,
Y 400x300x250mm 8kg qty4 (both upright H), T 300x200x150mm 1kg qty2,
top_only -- the same request as `web/src/test/mixedFixtures.ts`'s
`MIXED_FIXTURE_REQUEST`, on the acceptance-criteria GMA pallet
1219.2x1016x150mm 25kg, `max_load_height_mm` 1524, `max_gross_weight_kg`
1500), runs it through `build_mixed_pallets` directly, and writes the
request and result (`meta.timings_ms` zeroed).

Run with `env -u PYTHONPATH uv run python scripts/gen_contract.py`.
Idempotent: running it twice yields byte-identical output files (v1, v2,
v3 and v4, plus the vehicle v1 files).
"""

import argparse
import json
from pathlib import Path
from typing import Any

from palletopt_solver import Inputs, solve
from palletopt_solver.casedesign import design_cases
from palletopt_solver.casedesign.catalog import BOARDS, CASE_PRESETS
from palletopt_solver.casedesign.models import CaseDesignInputs
from palletopt_solver.innerdesign import (
    INNER_STYLE_DESCRIPTIONS,
    PAPERBOARDS,
    CaseDesignInputsV3,
    design_cases_v3,
)
from palletopt_solver.mixed import MixedPalletInputs, build_mixed_pallets
from palletopt_solver.vehicle import VEHICLE_PRESETS, VehicleLoadInputs, load_vehicle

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

# v3 (task A1): spec §1 criterion 1's product with a Designed inner [6]
# and case Search [4] (same request as
# solver/tests/innerdesign/test_oracles.py::_base_designed).
REQUEST_V3: dict[str, Any] = {
    "schema_version": 3,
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
    "sizing": {"kind": "search", "counts": [4]},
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
    "inner": {
        "style": "rte",
        "board": {
            "key": "sbs-18",
            "name": "SBS 18 pt",
            "caliper_mm": 0.457,
            "grammage_gsm": 396.0,
            "derived": False,
        },
        "blank": {"glue_mm": 15.0, "tuck_mm": 15.0},
        "clearance_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
        "allowed_upright": ["H"],
        "sizing": {"kind": "designed", "units_per_inner": [6]},
    },
}

# Vehicle v1 (task A1): the GMA starter load (spec §9's pallet-tool
# starter case, same numbers as api/tests/test_vehicle_api.py's
# `_starter_load_body`) plus a second Euro-pallet load (EUR1 footprint,
# same constant as solver/tests/vehicle/test_load.py), both carried in
# one iso-40 40' container request so the result's `loads`/`layouts`
# plurality is exercised. `vehicle` is filled in from `VEHICLE_PRESETS`
# in `main()` so it can never drift from the source table.
VEHICLE_LOADS: list[dict[str, Any]] = [
    {
        "key": "gma",
        "length_mm": 1219.2,
        "width_mm": 1016.0,
        "height_mm": 1524.0,
        "gross_weight_kg": 520.72,
        "units": 50,
    },
    {
        "key": "eur1",
        "length_mm": 1200.0,
        "width_mm": 800.0,
        "height_mm": 1000.0,
        "gross_weight_kg": 300.0,
        "units": 24,
    },
]

CONTRACT_DIR = Path(__file__).resolve().parent.parent / "docs" / "contract"
REQUEST_PATH = CONTRACT_DIR / "solve-request.v1.example.json"
RESULT_PATH = CONTRACT_DIR / "solve-result.v1.example.json"
REQUEST_V2_PATH = CONTRACT_DIR / "case-design-request.v2.example.json"
RESULT_V2_PATH = CONTRACT_DIR / "case-design-result.v2.example.json"
CATALOG_V2_PATH = CONTRACT_DIR / "catalog.v2.json"
REQUEST_V3_PATH = CONTRACT_DIR / "case-design-request.v3.example.json"
RESULT_V3_PATH = CONTRACT_DIR / "case-design-result.v3.example.json"
CATALOG_V3_PATH = CONTRACT_DIR / "catalog.v3.json"
VEHICLE_REQUEST_PATH = CONTRACT_DIR / "vehicle-load-request.v1.example.json"
VEHICLE_RESULT_PATH = CONTRACT_DIR / "vehicle-load-result.v1.example.json"

# v4 (task A1): criterion 3/11's three SKUs, the same request as
# web/src/test/mixedFixtures.ts's MIXED_FIXTURE_REQUEST (that fixture's
# docstring names this file as its replacement for the contract role).
REQUEST_V4: dict[str, Any] = {
    "schema_version": 4,
    "mode": "mixed_pallet",
    "skus": [
        {
            "sku_id": "X",
            "name": None,
            "length_mm": 400.0,
            "width_mm": 300.0,
            "height_mm": 250.0,
            "weight_kg": 10.0,
            "qty": 4,
            "allowed_upright": ["H"],
            "max_load_on_top_kg": None,
            "top_only": False,
        },
        {
            "sku_id": "Y",
            "name": None,
            "length_mm": 400.0,
            "width_mm": 300.0,
            "height_mm": 250.0,
            "weight_kg": 8.0,
            "qty": 4,
            "allowed_upright": ["H"],
            "max_load_on_top_kg": None,
            "top_only": False,
        },
        {
            "sku_id": "T",
            "name": None,
            "length_mm": 300.0,
            "width_mm": 200.0,
            "height_mm": 150.0,
            "weight_kg": 1.0,
            "qty": 2,
            "allowed_upright": ["H"],
            "max_load_on_top_kg": None,
            "top_only": True,
        },
    ],
    "pallet": {
        "name": "GMA 48\u00d740 in",
        "length_mm": 1219.2,
        "width_mm": 1016.0,
        "height_mm": 150.0,
        "weight_kg": 25.0,
    },
    "constraints": {
        "max_load_height_mm": 1524.0,
        "max_gross_weight_kg": 1500.0,
        "min_support_frac": 0.75,
    },
}
REQUEST_V4_PATH = CONTRACT_DIR / "mixed-pallet-request.v4.example.json"
RESULT_V4_PATH = CONTRACT_DIR / "mixed-pallet-result.v4.example.json"


def _write_json(path: Path, obj: dict[str, Any]) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _zeroed_timings(timings_ms: dict[str, float]) -> dict[str, float]:
    return {key: 0.0 for key in timings_ms}


def _paperboard_styles() -> list[dict[str, str]]:
    """Mirrors `GET /api/paperboards`' `styles` shape exactly (task A2,
    `routes_casedesign.paperboards_endpoint`): one `{key, label,
    description}` per `INNER_STYLE_DESCRIPTIONS` entry, `"<label>:
    <description>."` split on the first `": "`.
    """
    styles = []
    for key, text in INNER_STYLE_DESCRIPTIONS.items():
        label, _, description = text.partition(": ")
        styles.append({"key": key, "label": label, "description": description})
    return styles


def build_artifacts() -> dict[Path, Any]:
    """Build every `docs/contract/` artifact this script owns, in
    memory, without touching disk (task A3, R34/API-I1). `main()` and
    `--check` both call this single source of computation, so they can
    never disagree with each other the way the committed v4 result and
    a fresh `build_mixed_pallets()` call once did (API-C1).
    """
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

    case_inputs_v3 = CaseDesignInputsV3.model_validate(REQUEST_V3)
    case_result_v3 = design_cases_v3(case_inputs_v3).model_dump(mode="json")
    case_result_v3["meta"]["timings_ms"] = _zeroed_timings(case_result_v3["meta"]["timings_ms"])

    catalog_v3 = {
        "paperboards": [board.model_dump(mode="json") for board in PAPERBOARDS],
        "styles": _paperboard_styles(),
        "vehicles": [vehicle.model_dump(mode="json") for vehicle in VEHICLE_PRESETS],
    }

    vehicle = next(v for v in VEHICLE_PRESETS if v.key == "iso-40")
    vehicle_request: dict[str, Any] = {
        "schema_version": 1,
        "mode": "vehicle_load",
        "vehicle": vehicle.model_dump(mode="json"),
        "loads": VEHICLE_LOADS,
        "gap_mm": 0.0,
        "allow_rotation": True,
    }
    vehicle_inputs = VehicleLoadInputs.model_validate(vehicle_request)
    vehicle_result = load_vehicle(vehicle_inputs).model_dump(mode="json")
    vehicle_result["meta"]["timings_ms"] = _zeroed_timings(vehicle_result["meta"]["timings_ms"])

    mixed_inputs = MixedPalletInputs.model_validate(REQUEST_V4)
    mixed_result = build_mixed_pallets(mixed_inputs).model_dump(mode="json")
    mixed_result["meta"]["timings_ms"] = _zeroed_timings(mixed_result["meta"]["timings_ms"])

    return {
        REQUEST_PATH: REQUEST,
        RESULT_PATH: result,
        REQUEST_V2_PATH: REQUEST_V2,
        RESULT_V2_PATH: case_result,
        CATALOG_V2_PATH: catalog_v2,
        REQUEST_V3_PATH: REQUEST_V3,
        RESULT_V3_PATH: case_result_v3,
        CATALOG_V3_PATH: catalog_v3,
        VEHICLE_REQUEST_PATH: vehicle_request,
        VEHICLE_RESULT_PATH: vehicle_result,
        REQUEST_V4_PATH: REQUEST_V4,
        RESULT_V4_PATH: mixed_result,
    }


def write_artifacts(artifacts: dict[Path, Any]) -> None:
    CONTRACT_DIR.mkdir(parents=True, exist_ok=True)
    for path, obj in artifacts.items():
        _write_json(path, obj)


def _diff_paths(committed: Any, fresh: Any, prefix: str = "") -> list[str]:
    """Dotted/bracketed-path diff summary between a committed JSON
    value and a freshly-built one (task A3, R34/API-I1): named leaves
    for a `--check` failure message, not a full structural diff.
    """
    label = prefix or "<root>"
    if isinstance(committed, dict) and isinstance(fresh, dict):
        diffs: list[str] = []
        for key in sorted(set(committed) | set(fresh)):
            if key not in committed:
                diffs.append(f"{label}.{key}: missing in committed file")
            elif key not in fresh:
                diffs.append(f"{label}.{key}: missing in fresh build")
            else:
                diffs.extend(_diff_paths(committed[key], fresh[key], f"{label}.{key}"))
        return diffs
    if isinstance(committed, list) and isinstance(fresh, list):
        if len(committed) != len(fresh):
            return [f"{label}: length {len(committed)} (committed) != {len(fresh)} (fresh)"]
        diffs = []
        for i, (c, f) in enumerate(zip(committed, fresh, strict=True)):
            diffs.extend(_diff_paths(c, f, f"{label}[{i}]"))
        return diffs
    if committed != fresh:
        return [f"{label}: {committed!r} (committed) != {fresh!r} (fresh)"]
    return []


def check_artifacts(artifacts: dict[Path, Any]) -> dict[Path, list[str]]:
    """Compare each `{path: fresh_obj}` pair against the file committed
    on disk. Returns `{path: [diff summary lines]}` for every path that
    is missing or differs (empty dict when everything in `docs/contract/`
    is up to date) -- task A3's `gen_contract.py --check` mode, R34/API-I1.
    """
    problems: dict[Path, list[str]] = {}
    for path, fresh in artifacts.items():
        if not path.exists():
            problems[path] = [f"{path} does not exist (run scripts/gen_contract.py)"]
            continue
        committed = json.loads(path.read_text(encoding="utf-8"))
        diffs = _diff_paths(committed, fresh)
        if diffs:
            problems[path] = diffs
    return problems


def main(argv: list[str] | None = None) -> int:
    """`--check`: build every artifact in memory and compare it to
    `docs/contract/` without writing anything; exits 1 with a diff
    summary (naming `scripts/gen_contract.py` as the fix) if anything
    is stale or missing, 0 otherwise. No flag: writes the artifacts, as
    before -- `main()`'s original, no-args behaviour is unchanged.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify docs/contract/ matches a fresh build without writing anything; exit 1 if stale",
    )
    args = parser.parse_args(argv)

    artifacts = build_artifacts()

    if args.check:
        problems = check_artifacts(artifacts)
        if problems:
            print("docs/contract/ is stale -- run scripts/gen_contract.py to refresh it:")
            for path, diffs in problems.items():
                print(f"  {path}:")
                for line in diffs[:10]:
                    print(f"    {line}")
                if len(diffs) > 10:
                    print(f"    ... and {len(diffs) - 10} more")
            return 1
        print("docs/contract/ matches a fresh build (scripts/gen_contract.py --check: OK).")
        return 0

    write_artifacts(artifacts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
