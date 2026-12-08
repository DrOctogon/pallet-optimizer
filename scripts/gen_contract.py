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

Shipping (task 14): the `shipping-estimate`, `parcel-quote` and
`freight-quote` v1 examples (design spec §2.5/§4.3). The estimate pair is
the E1 package plus the F1 handling unit (spec §2.2/§2.3) through
`palletopt_solver.shipping.freight.estimate` with a fixed `today`
(2026-10-29). The quote pairs are produced by running the REAL quote
engine (`palletopt_api.quotes.engine.run_parcel`/`run_freight`) with the
fake provider (`PALLETOPT_QUOTES_FAKE=1`, scoped to the call) connected
through an in-memory `CredentialStore` stub (no file) and a fixed `now`
(2026-10-29T12:00:00Z) -- never a hand-written stub, so the examples are
the real wire shape. The freight request's lane is 93101 -> 10001,
pickup 2026-11-02, `liftgate_delivery`, the F1 handling unit x 8, both
`ltl` and `ftl` modes, and `parcel_packages` for one case size (E1) x
24; because FedEx (LTL) and Loadsmart (FTL) are gated (spec §3.1a), only
the fake provider is connected, so the example carries real LTL/FTL/
parcel lines and a compare strip alongside FedEx's and Loadsmart's real
gate errors. `meta.timings_ms` on both quote results is real wall-clock
and is zeroed after the call, like every other `*_result`'s timings
above.

Run with `env -u PYTHONPATH uv run python scripts/gen_contract.py`.
Idempotent: running it twice yields byte-identical output files (v1, v2,
v3 and v4, the vehicle v1 files, and the shipping estimate/parcel-quote/
freight-quote v1 files).
"""

import argparse
import json
import os
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from palletopt_api.quotes import engine as quote_engine
from palletopt_api.quotes.models import (
    FreightEstimate as QuoteFreightEstimate,
)
from palletopt_api.quotes.models import (
    QuoteFreightRequest,
    QuoteParcelRequest,
)
from palletopt_api.quotes.types import StoredCredential, provider_infos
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
from palletopt_solver.shipping.freight import estimate as shipping_estimate
from palletopt_solver.shipping.freight import handling_unit_estimate as shipping_handling_unit_estimate
from palletopt_solver.shipping.freight import shipment_estimate as shipping_shipment_estimate
from palletopt_solver.shipping.models import EstimateRequest
from palletopt_solver.shipping.models import HandlingUnitIn as ShippingHandlingUnitIn
from palletopt_solver.shipping.models import PackageIn as ShippingPackageIn
from palletopt_solver.shipping.parcel import parcel_estimate as shipping_parcel_estimate
from palletopt_solver.shipping.rules import current_rules as shipping_current_rules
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


# --- Task 14: shipping-quotes wire contracts (estimate, parcel and freight quote) ---
#
# Generated through the REAL quote engine (`palletopt_api.quotes.engine.run_parcel`/
# `run_freight`) with the fake provider connected (spec §4, C10) -- never a
# hand-written stub -- so the committed examples are exactly the wire shape a
# live quote produces. `today`/`now` are fixed so the files don't depend on the
# day the generator runs; `meta.timings_ms` is real wall-clock and is zeroed
# after the call for the same reason every other `*_result["meta"]["timings_ms"]`
# above is zeroed.

SHIPPING_TODAY = date(2026, 10, 29)
SHIPPING_NOW = datetime(2026, 10, 29, 12, 0, 0, tzinfo=UTC)

# E1 and E4 (spec §2.2 worked-example table): the two example packages shared
# by the estimate and parcel-quote examples below.
SHIPPING_E1_PACKAGE: dict[str, Any] = {
    "ref": "c1",
    "length_mm": 400.0,
    "width_mm": 300.0,
    "height_mm": 250.0,
    "weight_kg": 12.0,
}
SHIPPING_E4_PACKAGE: dict[str, Any] = {
    "ref": "c2",
    "length_mm": 300.0,
    "width_mm": 200.0,
    "height_mm": 150.0,
    "weight_kg": 2.0,
}

# F1 (spec §2.3): the v4 contract build B1's handling unit -- same numbers as
# docs/contract/mixed-pallet-request.v4.example.json's build B1 and
# api/tests/test_quote_engine.py's `_freight_req` fixture (1219.2x1016x550mm,
# 99 kg, the spec's worked 48x40x22 in / 218.258 lb / class 100 case).
SHIPPING_F1_HANDLING_UNIT: dict[str, Any] = {
    "ref": "B1",
    "length_mm": 1219.2,
    "width_mm": 1016.0,
    "height_mm": 550.0,
    "weight_kg": 99.0,
}

SHIPPING_ESTIMATE_REQUEST: dict[str, Any] = {
    "schema_version": 1,
    "packages": [SHIPPING_E1_PACKAGE],
    "handling_units": [{**SHIPPING_F1_HANDLING_UNIT, "count": 1, "stackable": False}],
}

# Parcel-quote request (task 14): tool "case", lane 93101 -> 10001, the E1 and
# E4 packages from spec §2.2.
PARCEL_QUOTE_REQUEST: dict[str, Any] = {
    "schema_version": 1,
    "tool": "case",
    "lane": {"from_zip": "93101", "to_zip": "10001"},
    "packages": [
        {**SHIPPING_E1_PACKAGE, "units_per_case": 24},
        {**SHIPPING_E4_PACKAGE, "units_per_case": 48},
    ],
    "hazmat": False,
}

# Freight-quote request (task 14): lane 93101 -> 10001, pickup 2026-11-02,
# liftgate_delivery, the F1 handling unit x 8, both ltl and ftl modes, and
# parcel_packages for one case size (E1) x 24.
FREIGHT_QUOTE_REQUEST: dict[str, Any] = {
    "schema_version": 1,
    "tool": "mixed",
    "hazmat": False,
    "lane": {
        "from_zip": "93101",
        "to_zip": "10001",
        "pickup_date": "2026-11-02",
        "accessorials": ["liftgate_delivery"],
    },
    "handling_units": [{**SHIPPING_F1_HANDLING_UNIT, "count": 8, "stackable": False}],
    "modes": ["ltl", "ftl"],
    "total_units": 8,
    "parcel_packages": [{**SHIPPING_E1_PACKAGE, "units_per_case": 24, "count": 24}],
}

SHIPPING_ESTIMATE_REQUEST_PATH = CONTRACT_DIR / "shipping-estimate-request.v1.example.json"
SHIPPING_ESTIMATE_RESULT_PATH = CONTRACT_DIR / "shipping-estimate-result.v1.example.json"
PARCEL_QUOTE_REQUEST_PATH = CONTRACT_DIR / "parcel-quote-request.v1.example.json"
PARCEL_QUOTE_RESULT_PATH = CONTRACT_DIR / "parcel-quote-result.v1.example.json"
FREIGHT_QUOTE_REQUEST_PATH = CONTRACT_DIR / "freight-quote-request.v1.example.json"
FREIGHT_QUOTE_RESULT_PATH = CONTRACT_DIR / "freight-quote-result.v1.example.json"


class _FakeOnlyCredentialStore:
    """A minimal in-memory `CredentialStore` (quotes/types.py's Protocol):
    the fake carrier only, never a file. Task 14 connects ONLY the fake
    provider, so the generated freight example gets real LTL/FTL/parcel
    lines from it while FedEx (LTL) and Loadsmart (FTL) still produce
    their real §3.1a gate errors -- exactly what a real deployment with
    only the fake carrier connected would return.
    """

    def __init__(self) -> None:
        self._creds: dict[str, StoredCredential] = {
            "fake": StoredCredential(
                provider="fake",
                environment="test",
                fields={"api_key": "fake"},
                secret_fields=frozenset({"api_key"}),
            )
        }

    def get(self, org_id: str, provider: str) -> StoredCredential | None:
        return self._creds.get(provider)

    def put(self, org_id: str, provider: str, cred: StoredCredential) -> None:
        self._creds[provider] = cred

    def delete(self, org_id: str, provider: str) -> None:
        self._creds.pop(provider, None)

    def list(self, org_id: str) -> list[StoredCredential]:
        return list(self._creds.values())

    def record_test(self, org_id: str, provider: str, result: object) -> None:
        pass

    def last_test(self, org_id: str, provider: str) -> None:
        return None


def _shipping_package_estimate(pkg: Any, rules: Any) -> Any:
    """Mirrors `routes_quotes.py`'s `_solver_package_estimate`: the real
    solver estimate for one `quotes.models.ParcelPackageIn`-shaped
    package, injected into `engine.run_parcel`/`run_freight` exactly as
    the live API injects it."""
    solver_pkg = ShippingPackageIn(
        ref=pkg.ref,
        length_mm=pkg.length_mm,
        width_mm=pkg.width_mm,
        height_mm=pkg.height_mm,
        weight_kg=pkg.weight_kg,
    )
    return shipping_parcel_estimate(solver_pkg, rules).by_carrier


def _shipping_freight_estimate(hus: list[Any], rules: Any) -> QuoteFreightEstimate:
    """Mirrors `routes_quotes.py`'s `_solver_freight_estimate`: the real
    solver freight estimate for `quotes.models.FreightHandlingUnitIn`-shaped
    handling units."""
    solver_hus = [
        ShippingHandlingUnitIn(
            ref=hu.ref,
            length_mm=hu.length_mm,
            width_mm=hu.width_mm,
            height_mm=hu.height_mm,
            weight_kg=hu.weight_kg,
            count=hu.count,
            stackable=hu.stackable,
        )
        for hu in hus
    ]
    return QuoteFreightEstimate(
        handling_units=[shipping_handling_unit_estimate(hu, rules) for hu in solver_hus],
        shipment=shipping_shipment_estimate(solver_hus, rules),
    )


def _build_shipping_quote_artifacts() -> dict[str, Any]:
    """The parcel- and freight-quote RESULTS (task 14), run through the
    REAL `engine.run_parcel`/`run_freight` with only the fake provider
    connected. `PALLETOPT_QUOTES_FAKE=1` is set only for the duration of
    these two calls and restored in `finally`: `providers.is_available`/
    `load_provider` read this env var at call time, not at import time
    (api/src/palletopt_api/quotes/providers/__init__.py), so scoping it
    this tightly means loading `gen_contract.py` by file path
    (`test_gen_contract_check.py`'s own pattern) never leaves the fake
    provider available to any other test sharing this process.
    """
    previous_fake_env = os.environ.get("PALLETOPT_QUOTES_FAKE")
    os.environ["PALLETOPT_QUOTES_FAKE"] = "1"
    try:
        rules = shipping_current_rules(SHIPPING_TODAY)
        store = _FakeOnlyCredentialStore()
        infos = provider_infos(fake_enabled=True)

        parcel_req = QuoteParcelRequest.model_validate(PARCEL_QUOTE_REQUEST)
        parcel_result = quote_engine.run_parcel(
            "local",
            store,
            parcel_req,
            infos=infos,
            estimate_package=lambda pkg: _shipping_package_estimate(pkg, rules),
            now=SHIPPING_NOW,
        )
        parcel_result_json = parcel_result.model_dump(mode="json")
        parcel_result_json["meta"]["timings_ms"] = _zeroed_timings(parcel_result_json["meta"]["timings_ms"])

        freight_req = QuoteFreightRequest.model_validate(FREIGHT_QUOTE_REQUEST)
        freight_result = quote_engine.run_freight(
            "local",
            store,
            freight_req,
            infos=infos,
            estimate_freight=lambda hus: _shipping_freight_estimate(hus, rules),
            estimate_package=lambda pkg: _shipping_package_estimate(pkg, rules),
            now=SHIPPING_NOW,
        )
        freight_result_json = freight_result.model_dump(mode="json")
        freight_result_json["meta"]["timings_ms"] = _zeroed_timings(freight_result_json["meta"]["timings_ms"])
    finally:
        if previous_fake_env is None:
            os.environ.pop("PALLETOPT_QUOTES_FAKE", None)
        else:
            os.environ["PALLETOPT_QUOTES_FAKE"] = previous_fake_env

    return {"parcel": parcel_result_json, "freight": freight_result_json}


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

    # Task 14: shipping estimate (pure solver call, no meta/timings to zero)
    # plus the parcel- and freight-quote results (via the real engine + fake
    # provider, see `_build_shipping_quote_artifacts`).
    shipping_estimate_request = EstimateRequest.model_validate(SHIPPING_ESTIMATE_REQUEST)
    shipping_estimate_result = shipping_estimate(shipping_estimate_request, SHIPPING_TODAY).model_dump(
        mode="json"
    )
    shipping_quotes = _build_shipping_quote_artifacts()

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
        SHIPPING_ESTIMATE_REQUEST_PATH: SHIPPING_ESTIMATE_REQUEST,
        SHIPPING_ESTIMATE_RESULT_PATH: shipping_estimate_result,
        PARCEL_QUOTE_REQUEST_PATH: PARCEL_QUOTE_REQUEST,
        PARCEL_QUOTE_RESULT_PATH: shipping_quotes["parcel"],
        FREIGHT_QUOTE_REQUEST_PATH: FREIGHT_QUOTE_REQUEST,
        FREIGHT_QUOTE_RESULT_PATH: shipping_quotes["freight"],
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
