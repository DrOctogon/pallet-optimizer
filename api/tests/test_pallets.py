PRESET_KEYS = [
    "gma-48x40",
    "eur-1",
    "iso-1200x1000",
    "au-1165",
    "us-half-48x20",
    "us-quarter-24x20",
    "eur-6",
    "eur-quarter",
]


def test_presets(client):
    resp = client.get("/api/pallets")
    assert resp.status_code == 200
    body = resp.json()
    assert [p["key"] for p in body["presets"]] == PRESET_KEYS
    assert body["custom"] == []


def test_custom_pallet_crud(client):
    payload = {"name": "My dock pallet", "length_mm": 1200.0, "width_mm": 800.0,
               "height_mm": 150.0, "weight_kg": 25.0}
    create_resp = client.post("/api/pallets", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert "id" in created
    assert created["name"] == payload["name"]
    pallet_id = created["id"]

    listed = client.get("/api/pallets").json()
    assert [c["id"] for c in listed["custom"]] == [pallet_id]

    delete_resp = client.delete(f"/api/pallets/{pallet_id}")
    assert delete_resp.status_code == 204

    delete_again = client.delete(f"/api/pallets/{pallet_id}")
    assert delete_again.status_code == 404
    assert delete_again.json() == {"error": "not_found"}


def test_custom_pallet_422(client):
    payload = {"name": "Bad pallet", "length_mm": 0, "width_mm": 800.0,
               "height_mm": 150.0, "weight_kg": 25.0}
    resp = client.post("/api/pallets", json=payload)
    assert resp.status_code == 422
