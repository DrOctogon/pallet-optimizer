"""Tests for `POST /api/mixed-pallet` and the mixed-pallet v4 project
dispatch (design spec §6, §7, A-I1; task A1).
"""

import copy

import palletopt_api.main as api_main
import palletopt_api.routes_mixed as routes_mixed
from palletopt_solver.mixed import (
    LowerBound,
    MixedMeta,
    MixedPalletResult,
    MixedSummary,
)
from palletopt_solver.mixed.limits import MixedLimitError
from palletopt_solver.vehicle import VEHICLE_PRESETS

GMA_PALLET = {
    "name": "GMA 48x40 in",
    "length_mm": 1219.2,
    "width_mm": 1016.0,
    "height_mm": 150.0,
    "weight_kg": 25.0,
}
GMA_CONSTRAINTS = {"max_load_height_mm": 1524.0, "max_gross_weight_kg": 1500.0, "min_support_frac": 0.75}


def _sku(sku_id: str, **overrides) -> dict:
    base = {
        "sku_id": sku_id,
        "name": None,
        "length_mm": 400.0,
        "width_mm": 300.0,
        "height_mm": 250.0,
        "weight_kg": 10.0,
        "qty": 4,
        "allowed_upright": ["H"],
        "max_load_on_top_kg": None,
        "top_only": False,
    }
    base.update(overrides)
    return base


def _mixed_inputs(skus: list[dict] | None = None, **overrides) -> dict:
    """Criterion 3 + 11's X, Y (mixing saves a pallet; both upright H)."""
    body = {
        "schema_version": 4,
        "mode": "mixed_pallet",
        "skus": skus
        if skus is not None
        else [
            _sku("X", weight_kg=10.0, qty=4),
            _sku("Y", weight_kg=8.0, qty=4),
        ],
        "pallet": GMA_PALLET,
        "constraints": GMA_CONSTRAINTS,
    }
    body.update(overrides)
    return body


# --- round trip --------------------------------------------------------


def test_mixed_pallet_round_trip(client):
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs())
    assert resp.status_code == 200
    body = resp.json()
    assert body["schema_version"] == 4
    assert body["mode"] == "mixed_pallet"
    assert body["summary"]["pallets"] == 1  # criterion 3: mixing saves a pallet
    assert body["summary"]["cases"] == 8
    assert body["meta"]["pool_degraded"] is False


# --- 422s (validation, before any solve runs) --------------------------


def test_mixed_pallet_duplicate_sku_id_422(client):
    skus = [_sku("X"), _sku("Y"), _sku("X")]
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs(skus=skus))
    assert resp.status_code == 422
    locs = [tuple(e["loc"]) for e in resp.json()["detail"]]
    assert ("body", "skus", 2, "sku_id") in locs


def test_mixed_pallet_total_qty_over_cap_422(client):
    skus = [
        _sku("A", length_mm=100.0, width_mm=100.0, height_mm=100.0, weight_kg=1.0, qty=11000),
        _sku("B", length_mm=100.0, width_mm=100.0, height_mm=100.0, weight_kg=1.0, qty=11000),
    ]
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs(skus=skus))
    assert resp.status_code == 422
    locs = [tuple(e["loc"]) for e in resp.json()["detail"]]
    assert ("body", "skus") in locs
    msg = next(e["msg"] for e in resp.json()["detail"] if tuple(e["loc"]) == ("body", "skus"))
    assert "22000" in msg


def test_mixed_pallet_raw_bound_over_cap_422(client):
    """A single SKU heavy enough that the §4.4 raw bound (pre-search,
    weight term) alone exceeds MAX_PALLETS, without tripping the total
    qty cap: weight 10,000 kg x qty 300 = 3,000,000 kg / 1,475 kg payload
    => weight_bound 2,034 > 2,000.
    """
    skus = [_sku("H", length_mm=1000.0, width_mm=1000.0, height_mm=1000.0, weight_kg=10000.0, qty=300)]
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs(skus=skus))
    assert resp.status_code == 422
    locs = [tuple(e["loc"]) for e in resp.json()["detail"]]
    assert ("body", "skus") in locs
    msg = next(e["msg"] for e in resp.json()["detail"] if tuple(e["loc"]) == ("body", "skus"))
    assert "2000" in msg


# --- B2/B9 (task A4, spec §2): max_cog_offset_mm validation + wire fields --


def test_mixed_pallet_max_cog_offset_mm_negative_422(client):
    constraints = {**GMA_CONSTRAINTS, "max_cog_offset_mm": -1.0}
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs(constraints=constraints))
    assert resp.status_code == 422
    locs = [tuple(e["loc"]) for e in resp.json()["detail"]]
    assert ("body", "constraints", "max_cog_offset_mm") in locs


def test_mixed_pallet_max_cog_offset_mm_over_5000_422(client):
    constraints = {**GMA_CONSTRAINTS, "max_cog_offset_mm": 5001.0}
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs(constraints=constraints))
    assert resp.status_code == 422
    locs = [tuple(e["loc"]) for e in resp.json()["detail"]]
    assert ("body", "constraints", "max_cog_offset_mm") in locs


def test_mixed_pallet_max_cog_offset_mm_absent_means_no_limit(client):
    """GMA_CONSTRAINTS doesn't set the field at all; B2's default (`None`)
    applies, so the result's builds carry `cog_within_limit: null`.
    """
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs())
    assert resp.status_code == 200
    body = resp.json()
    assert body["builds"]
    assert all(build["cog_within_limit"] is None for build in body["builds"])


def test_mixed_pallet_max_cog_offset_mm_explicit_null_means_no_limit(client):
    constraints = {**GMA_CONSTRAINTS, "max_cog_offset_mm": None}
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs(constraints=constraints))
    assert resp.status_code == 200
    body = resp.json()
    assert body["builds"]
    assert all(build["cog_within_limit"] is None for build in body["builds"])


def test_mixed_pallet_result_carries_the_three_new_balance_fields(client):
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs())
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body["summary"]["max_cog_offset_mm"], float)
    assert body["builds"]
    for build in body["builds"]:
        assert isinstance(build["cog_offset_mm"], float)
        assert "cog_within_limit" in build  # None (no limit here) is a valid value


# --- R16: MixedLimitError (raised during the build, not validation) ----


def test_mixed_pallet_all_plans_abandoned_maps_to_422(client, monkeypatch):
    def _boom(inputs, *, executor=None):
        raise MixedLimitError("This order needs more than 2,000 pallets (limit 2,000).")

    monkeypatch.setattr(routes_mixed, "build_mixed_pallets", _boom)
    resp = client.post("/api/mixed-pallet", json=_mixed_inputs())
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail == [
        {
            "loc": ["body", "skus"],
            "msg": "This order needs more than 2,000 pallets (limit 2,000).",
            "type": "value_error",
        }
    ]


# --- degraded pool (same seam as routes_casedesign.py) ------------------


def _fake_executor():
    class _FakeExecutor:
        def __init__(self):
            self.shutdown_calls = []

        def shutdown(self, *, wait, cancel_futures):
            self.shutdown_calls.append((wait, cancel_futures))

    return _FakeExecutor()


def _degraded_result() -> MixedPalletResult:
    return MixedPalletResult(
        schema_version=4,
        mode="mixed_pallet",
        summary=MixedSummary(
            pallets=0,
            builds=0,
            cases=0,
            lower_bound=LowerBound(volume=0, weight=0, value=0),
            volume_used_frac=0.0,
            full_layers=0,
            mixed_layers=0,
            strategy="separate",
            plan="separate",
            top_only_pallets=0,
            max_cog_offset_mm=0.0,
        ),
        builds=[],
        sku_totals=[],
        unplaceable=[],
        meta=MixedMeta(timings_ms={"total": 0.0}, pool_degraded=True, plans_tried=[]),
    )


def test_mixed_pallet_degraded_pool_replaced(client, monkeypatch):
    old_executor = _fake_executor()
    new_executor = _fake_executor()
    client.app.state.case_executor = old_executor
    monkeypatch.setattr(api_main, "_build_case_executor", lambda: new_executor)
    monkeypatch.setattr(
        routes_mixed, "build_mixed_pallets", lambda inputs, *, executor=None: _degraded_result()
    )

    resp = client.post("/api/mixed-pallet", json=_mixed_inputs())
    assert resp.status_code == 200
    assert resp.json()["meta"]["pool_degraded"] is True
    assert old_executor.shutdown_calls == [(False, True)]
    assert client.app.state.case_executor is new_executor


# --- projects: v4 union + (4, "mixed_pallet") dispatch ------------------


def _project_payload(inputs: dict, *, vehicle_load: dict | None = None, name: str = "Mixed order") -> dict:
    return {
        "name": name,
        "unit_system": "metric",
        "inputs": inputs,
        "selected_solution_key": None,
        "vehicle_load": vehicle_load,
    }


def test_project_v4_create_get_duplicate(client):
    inputs = _mixed_inputs()
    created = client.post("/api/projects", json=_project_payload(inputs)).json()
    assert created["inputs"]["schema_version"] == 4
    assert created["inputs"]["mode"] == "mixed_pallet"
    assert created["vehicle_load"] is None

    get_resp = client.get(f"/api/projects/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json() == created

    duplicate = client.post("/api/projects", json=_project_payload(inputs, name="Mixed order (copy)")).json()
    assert duplicate["id"] != created["id"]
    assert duplicate["inputs"] == created["inputs"]


def test_project_v4_vehicle_load_non_null_422(client):
    preset = next(v for v in VEHICLE_PRESETS if v.key == "iso-40").model_dump(mode="json")
    vehicle_load = {"vehicle": preset, "gap_mm": 0.0, "allow_rotation": True, "rank_by_vehicle": False}
    resp = client.post("/api/projects", json=_project_payload(_mixed_inputs(), vehicle_load=vehicle_load))
    assert resp.status_code == 422


def test_v1_v2_v3_projects_unaffected_by_v4_union_addition(client, valid_inputs):
    """Sanity check for the union widening (seams §2.2): an existing v1
    project still round-trips through `ProjectInputs` unchanged."""
    payload = {
        "name": "V1 order",
        "unit_system": "metric",
        "inputs": copy.deepcopy(valid_inputs),
        "selected_solution_key": None,
    }
    created = client.post("/api/projects", json=payload).json()
    assert created["inputs"]["schema_version"] == 1
