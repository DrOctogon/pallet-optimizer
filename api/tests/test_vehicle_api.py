"""`/api/vehicle-load`, `/api/vehicles` and `/api/paperboards` endpoint
tests (design spec §6.1-6.5, §7, §8; task A2). Mirrors `test_pallets.py`
for the vehicles CRUD and `test_casedesign_api.py`'s 422 `loc` shape.
"""

from palletopt_solver.vehicle import VEHICLE_PRESETS

PAPERBOARD_KEYS = ["sbs-16", "sbs-18", "sbs-24", "fbb-18", "ccnb-20"]
STYLE_KEYS = ["rte", "ste", "seal_end", "auto_bottom"]

GMA = (1219.2, 1016.0)


def _preset_dict(key: str) -> dict:
    return next(v for v in VEHICLE_PRESETS if v.key == key).model_dump(mode="json")


# --- GET /api/paperboards ---------------------------------------------------


def test_paperboards_served(client):
    resp = client.get("/api/paperboards")
    assert resp.status_code == 200
    body = resp.json()
    assert [b["key"] for b in body["paperboards"]] == PAPERBOARD_KEYS
    assert [s["key"] for s in body["styles"]] == STYLE_KEYS


def test_paperboards_style_label_and_description(client):
    body = client.get("/api/paperboards").json()
    rte = next(s for s in body["styles"] if s["key"] == "rte")
    # Wording matches web INNER_STYLES (controller finding: catalog wording
    # had diverged from the reviewed UI copy; Python now mirrors it).
    assert rte["label"] == "Reverse tuck end"
    assert rte["description"] == "The top and bottom tucks fold in from opposite panels."


# --- POST /api/vehicle-load --------------------------------------------------


def _starter_load_body(vehicle_key: str) -> dict:
    return {
        "schema_version": 1,
        "mode": "vehicle_load",
        "vehicle": _preset_dict(vehicle_key),
        "loads": [
            {
                "key": "gma",
                "length_mm": GMA[0],
                "width_mm": GMA[1],
                "height_mm": 1524.0,
                "gross_weight_kg": 520.72,
                "units": 50,
            }
        ],
        "gap_mm": 0.0,
        "allow_rotation": True,
    }


def test_vehicle_load_starter_load_53_van_gives_30(client):
    """Review Focus baseline (spec §6.6, T2's `test_starter_53_van`): the
    GMA starter load in a 53' van gives 30, floor-limited, all turned.
    """
    resp = client.post("/api/vehicle-load", json=_starter_load_body("us-53-van"))
    assert resp.status_code == 200
    body = resp.json()
    load = body["loads"][0]
    assert load["count"] == 30
    assert load["limiting"] == "floor"
    assert load["turned_count"] == 30
    assert load["units_per_vehicle"] == 30 * 50
    assert load["layout_key"] is not None
    assert body["layouts"][load["layout_key"]]["proven_optimal"] is True


def test_vehicle_load_51_footprints_422_loc_loads(client):
    body = _starter_load_body("us-53-van")
    body["loads"] = [
        {
            "key": f"load-{i}",
            "length_mm": 300.0 + i * 10,
            "width_mm": 300.0,
            "height_mm": 1000.0,
            "gross_weight_kg": 10.0,
            "units": 1,
        }
        for i in range(51)
    ]
    resp = client.post("/api/vehicle-load", json=body)
    assert resp.status_code == 422
    locs = [tuple(entry["loc"]) for entry in resp.json()["detail"]]
    assert any(loc[-1] == "loads" for loc in locs)


# --- /api/vehicles CRUD ------------------------------------------------------


def test_vehicles_presets_served(client):
    resp = client.get("/api/vehicles")
    assert resp.status_code == 200
    body = resp.json()
    assert [v["key"] for v in body["presets"]] == [v.key for v in VEHICLE_PRESETS]
    assert body["custom"] == []


def test_custom_vehicle_crud(client):
    payload = {**_preset_dict("us-53-van"), "key": "my-trailer", "name": "My trailer", "kind": "custom"}
    create_resp = client.post("/api/vehicles", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert "id" in created
    assert "created_at" not in created  # web's `customVehicleSchema` has no `created_at` (A2 deviation)
    assert created["name"] == payload["name"]
    vehicle_id = created["id"]

    listed = client.get("/api/vehicles").json()
    assert [c["id"] for c in listed["custom"]] == [vehicle_id]
    assert listed["custom"][0]["name"] == payload["name"]

    delete_resp = client.delete(f"/api/vehicles/{vehicle_id}")
    assert delete_resp.status_code == 204

    delete_again = client.delete(f"/api/vehicles/{vehicle_id}")
    assert delete_again.status_code == 404
    assert delete_again.json() == {"error": "not_found"}


def test_custom_vehicle_422(client):
    payload = {**_preset_dict("us-53-van"), "max_payload_kg": -1}
    resp = client.post("/api/vehicles", json=payload)
    assert resp.status_code == 422


def test_preset_vehicle_cannot_be_deleted(client):
    resp = client.delete("/api/vehicles/iso-20")
    assert resp.status_code == 404
    assert resp.json() == {"error": "not_found"}
