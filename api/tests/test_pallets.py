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


def test_preset_names_use_multiplication_sign(client):
    resp = client.get("/api/pallets")
    names = {p["key"]: p["name"] for p in resp.json()["presets"]}
    assert names["gma-48x40"] == "GMA 48\u00d740 in"
    assert names["eur-1"] == "EUR 1 (EPAL) 1200\u00d7800"
    assert names["iso-1200x1000"] == "ISO 1200\u00d71000"
    assert names["au-1165"] == "Australian 1165\u00d71165"
    assert names["us-half-48x20"] == "US half 48\u00d720 in"
    assert names["us-quarter-24x20"] == "US quarter 24\u00d720 in"
    assert names["eur-6"] == "EUR 6 half 800\u00d7600"
    assert names["eur-quarter"] == "Quarter 600\u00d7400"


def test_custom_pallet_crud(client):
    payload = {
        "name": "My dock pallet",
        "length_mm": 1200.0,
        "width_mm": 800.0,
        "height_mm": 150.0,
        "weight_kg": 25.0,
    }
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
    payload = {"name": "Bad pallet", "length_mm": 0, "width_mm": 800.0, "height_mm": 150.0, "weight_kg": 25.0}
    resp = client.post("/api/pallets", json=payload)
    assert resp.status_code == 422
