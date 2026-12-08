"""`POST /api/quotes/parcel` and `POST /api/quotes/freight` (Phase 6 spec
§4.3, task 7): engine wiring, validation, Origin guard, `quotes_busy`,
and the quote_history write.
"""

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from palletopt_api import db
from palletopt_api.main import create_app
from palletopt_api.quotes import engine

ORIGIN = "http://localhost:5173"
JSON_HEADERS = {"Origin": ORIGIN, "Content-Type": "application/json"}
TODAY = date.today()


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "t.db"


@pytest.fixture
def quotes_client(tmp_path, db_path, monkeypatch):
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    app = create_app(db_path)
    return TestClient(app, raise_server_exceptions=False)


def _connect_fake(client, secret: str | None = None) -> None:
    client.put(
        "/api/carriers/fake",
        json={"environment": "test", "fields": {"api_key": secret or "fake_key"}},
        headers=JSON_HEADERS,
    )


def _connect_fedex(client) -> None:
    client.put(
        "/api/carriers/fedex",
        json={
            "environment": "test",
            "fields": {
                "client_id": "id1",
                "client_secret": "secret12",
                "account_number": "acct1",
            },
        },
        headers=JSON_HEADERS,
    )


def _parcel_req(**over) -> dict:
    base = {
        "schema_version": 1,
        "tool": "case",
        "lane": {"from_zip": "93101", "to_zip": "10001"},
        "packages": [
            {
                "ref": "c1",
                "length_mm": 400,
                "width_mm": 300,
                "height_mm": 250,
                "weight_kg": 12,
                "units_per_case": 24,
            }
        ],
    }
    base.update(over)
    return base


def _freight_req(**over) -> dict:
    base = {
        "schema_version": 1,
        "tool": "pallet",
        "lane": {
            "from_zip": "93101",
            "to_zip": "10001",
            "pickup_date": (TODAY + timedelta(days=2)).isoformat(),
        },
        "handling_units": [
            {
                "ref": "B1",
                "length_mm": 1219.2,
                "width_mm": 1016,
                "height_mm": 550,
                "weight_kg": 99.0,
                "count": 1,
            }
        ],
        "modes": ["ltl", "ftl"],
    }
    base.update(over)
    return base


# --- parcel happy path -------------------------------------------------------


def test_quote_parcel_happy_path_with_fake_provider(quotes_client):
    _connect_fake(quotes_client)
    r = quotes_client.post("/api/quotes/parcel", json=_parcel_req(), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    pkg = body["packages"][0]
    assert pkg["ref"] == "c1"
    codes = {line["service_code"] for line in pkg["lines"]}
    assert codes == {"FAKE_GROUND", "FAKE_EXPRESS"}
    assert pkg["cheapest"] is not None
    assert body["errors"] == []


def test_quote_parcel_history_row_written(quotes_client, db_path):
    _connect_fake(quotes_client)
    r = quotes_client.post("/api/quotes/parcel", json=_parcel_req(), headers=JSON_HEADERS)
    assert r.status_code == 200
    with db.connect(db_path) as conn:
        rows = db.list_quote_history(conn, "local", limit=10, offset=0)
    assert len(rows) == 1
    assert rows[0]["tool"] == "case"
    assert rows[0]["kind"] == "parcel"


def test_quote_parcel_history_contains_no_secret(quotes_client, db_path):
    secret = f"api_key_fake_{uuid.uuid4().hex}"
    _connect_fake(quotes_client, secret=secret)
    quotes_client.post("/api/quotes/parcel", json=_parcel_req(), headers=JSON_HEADERS)
    with db.connect(db_path) as conn:
        rows = db.list_quote_history(conn, "local", limit=10, offset=0)
    assert len(rows) == 1
    assert secret not in rows[0]["request_json"]
    assert secret not in rows[0]["response_json"]


# --- R25 defence in depth: _write_history scrubs the response JSON ----------
# --- independently of whatever the adapter raised ---------------------------


def test_write_history_scrubs_response_json_even_if_adapter_leaks_secret(quotes_client, db_path, monkeypatch):
    secret = f"fedex-client-secret-{uuid.uuid4().hex}"
    quotes_client.put(
        "/api/carriers/fedex",
        json={
            "environment": "test",
            "fields": {"client_id": "id1", "client_secret": secret, "account_number": "acct1"},
        },
        headers=JSON_HEADERS,
    )

    from palletopt_api.quotes.errors import ProviderError
    from palletopt_api.quotes.providers.fedex import FedExProvider

    def _leaking_parcel_rates(self, ctx, lane, pkg):
        # Simulates a hypothetical future adapter regression that forgot
        # to redact -- `_write_history` is the backstop for this case.
        raise ProviderError("auth_failed", f"leaked secret: {secret}")

    monkeypatch.setattr(FedExProvider, "parcel_rates", _leaking_parcel_rates)

    r = quotes_client.post("/api/quotes/parcel", json=_parcel_req(providers=["fedex"]), headers=JSON_HEADERS)
    assert r.status_code == 200
    with db.connect(db_path) as conn:
        rows = db.list_quote_history(conn, "local", limit=10, offset=0)
    assert len(rows) == 1
    assert secret not in rows[0]["response_json"]
    assert secret not in rows[0]["request_json"]


def test_quote_parcel_not_connected(quotes_client):
    r = quotes_client.post("/api/quotes/parcel", json=_parcel_req(), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["packages"][0]["lines"] == []
    assert any(e["code"] == "not_connected" for e in body["errors"])


# --- R18/M2: unknown `providers` names are a validation error, not a ---------
# --- silent empty-result filter ----------------------------------------------


def test_quote_parcel_unknown_provider_name_is_422(quotes_client):
    r = quotes_client.post(
        "/api/quotes/parcel",
        json=_parcel_req(providers=["easy_post"]),
        headers=JSON_HEADERS,
    )
    assert r.status_code == 422
    locs = [e["loc"] for e in r.json()["detail"]]
    assert ["body", "providers"] in locs


def test_quote_freight_unknown_provider_name_is_422(quotes_client):
    r = quotes_client.post(
        "/api/quotes/freight",
        json=_freight_req(providers=["dhl_express"]),
        headers=JSON_HEADERS,
    )
    assert r.status_code == 422
    locs = [e["loc"] for e in r.json()["detail"]]
    assert ["body", "providers"] in locs


def test_quote_parcel_hazmat_returns_estimate_and_error(quotes_client):
    _connect_fake(quotes_client)
    r = quotes_client.post("/api/quotes/parcel", json=_parcel_req(hazmat=True), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["packages"][0]["lines"] == []
    assert body["packages"][0]["estimate"]["fedex"] is not None
    assert body["errors"] == [
        {
            "provider": None,
            "code": "hazmat_unsupported",
            "message": "Hazmat shipments aren't supported yet — get a quote directly from the carrier.",
            "mode": "parcel",
            "package_ref": None,
            "retry_after_s": None,
        }
    ]


# --- parcel validation (422) -------------------------------------------------


def test_quote_parcel_rejects_too_many_packages(quotes_client):
    req = _parcel_req(
        packages=[
            {
                "ref": f"c{i}",
                "length_mm": 100,
                "width_mm": 100,
                "height_mm": 100,
                "weight_kg": 1,
                "units_per_case": 1,
            }
            for i in range(6)
        ]
    )
    r = quotes_client.post("/api/quotes/parcel", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "packages"]


def test_quote_parcel_rejects_bad_zip(quotes_client):
    req = _parcel_req(lane={"from_zip": "abc", "to_zip": "10001"})
    r = quotes_client.post("/api/quotes/parcel", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "lane", "from_zip"]


def test_quote_parcel_ship_date_before_window_422(quotes_client):
    req = _parcel_req(
        lane={
            "from_zip": "93101",
            "to_zip": "10001",
            "ship_date": (TODAY - timedelta(days=1)).isoformat(),
        }
    )
    r = quotes_client.post("/api/quotes/parcel", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "lane", "ship_date"]


def test_quote_parcel_ship_date_after_window_422(quotes_client):
    req = _parcel_req(
        lane={
            "from_zip": "93101",
            "to_zip": "10001",
            "ship_date": (TODAY + timedelta(days=31)).isoformat(),
        }
    )
    r = quotes_client.post("/api/quotes/parcel", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "lane", "ship_date"]


def test_quote_parcel_ship_date_on_window_edges_ok(quotes_client):
    _connect_fake(quotes_client)
    for offset in (0, 30):
        req = _parcel_req(
            lane={
                "from_zip": "93101",
                "to_zip": "10001",
                "ship_date": (TODAY + timedelta(days=offset)).isoformat(),
            }
        )
        r = quotes_client.post("/api/quotes/parcel", json=req, headers=JSON_HEADERS)
        assert r.status_code == 200


# --- Origin guard -------------------------------------------------------------


def test_quote_parcel_origin_missing_403(quotes_client):
    r = quotes_client.post(
        "/api/quotes/parcel", json=_parcel_req(), headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 403


def test_quote_parcel_origin_null_403(quotes_client):
    r = quotes_client.post(
        "/api/quotes/parcel",
        json=_parcel_req(),
        headers={"Origin": "null", "Content-Type": "application/json"},
    )
    assert r.status_code == 403


def test_quote_parcel_origin_foreign_403(quotes_client):
    r = quotes_client.post(
        "/api/quotes/parcel",
        json=_parcel_req(),
        headers={"Origin": "https://evil.example", "Content-Type": "application/json"},
    )
    assert r.status_code == 403


# --- quotes_busy -> 429 -------------------------------------------------------


def test_quote_parcel_busy_returns_429(quotes_client):
    _connect_fake(quotes_client)
    import threading

    original = engine._SEMAPHORE
    engine._SEMAPHORE = threading.BoundedSemaphore(1)
    engine._SEMAPHORE.acquire()
    try:
        r = quotes_client.post("/api/quotes/parcel", json=_parcel_req(), headers=JSON_HEADERS)
        assert r.status_code == 429
        assert r.json() == {"error": "quotes_busy"}
    finally:
        engine._SEMAPHORE = original


# --- freight happy path -------------------------------------------------------


def test_quote_freight_happy_path_with_fake_provider(quotes_client):
    _connect_fake(quotes_client)
    r = quotes_client.post("/api/quotes/freight", json=_freight_req(), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert len(body["ltl"]) == 1
    assert len(body["ftl"]) == 1
    assert body["ltl"][0]["service_code"] == "FAKE_LTL"
    assert body["ftl"][0]["service_code"] == "FAKE_FTL"
    modes = {c["mode"] for c in body["compare"]}
    assert modes == {"ltl", "ftl"}
    # fedex (ltl) and loadsmart (ftl) are gated (spec §3.1a) -- they always
    # surface `provider_not_available`, connected or not, alongside fake's lines.
    codes = {(e["provider"], e["mode"], e["code"]) for e in body["errors"]}
    assert codes == {
        ("fedex", "ltl", "provider_not_available"),
        ("loadsmart", "ftl", "provider_not_available"),
    }


def test_quote_freight_history_row_written(quotes_client, db_path):
    _connect_fake(quotes_client)
    r = quotes_client.post("/api/quotes/freight", json=_freight_req(), headers=JSON_HEADERS)
    assert r.status_code == 200
    with db.connect(db_path) as conn:
        rows = db.list_quote_history(conn, "local", limit=10, offset=0)
    assert len(rows) == 1
    assert rows[0]["tool"] == "pallet"
    assert rows[0]["kind"] == "freight"


def test_quote_freight_not_connected(quotes_client):
    """Neither mode has a live, non-gated provider: fedex (ltl) and
    loadsmart (ftl) are gated (spec §3.1a), so `provider_not_available`
    masks `not_connected` for both -- the gated-mode error always wins."""
    r = quotes_client.post("/api/quotes/freight", json=_freight_req(), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["ltl"] == []
    assert body["ftl"] == []
    codes = {e["code"] for e in body["errors"]}
    assert codes == {"provider_not_available"}


def test_quote_freight_hazmat_returns_estimate_and_error(quotes_client):
    _connect_fake(quotes_client)
    r = quotes_client.post("/api/quotes/freight", json=_freight_req(hazmat=True), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["ltl"] == []
    assert body["ftl"] == []
    assert body["estimate"]["shipment"] is not None
    assert body["errors"][0]["code"] == "hazmat_unsupported"


def test_quote_freight_gated_provider_not_available(quotes_client):
    _connect_fedex(quotes_client)
    r = quotes_client.post("/api/quotes/freight", json=_freight_req(modes=["ltl"]), headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["ltl"] == []
    errs = [e for e in body["errors"] if e["provider"] == "fedex"]
    assert errs and errs[0]["code"] == "provider_not_available"


def test_quote_freight_parcel_mode_not_connected(quotes_client):
    """R19: `parcel_packages` within a freight request uses the un-gated
    parcel providers; with nothing connected, no parcel line is produced
    AND the response now reports one `not_connected` error for the
    parcel mode (the task-7 report's open gap -- previously this
    silently returned `parcel: {lines: [], ...}` with no error at all)."""
    req = _freight_req(
        parcel_packages=[
            {
                "ref": "p1",
                "length_mm": 100,
                "width_mm": 100,
                "height_mm": 100,
                "weight_kg": 1,
                "units_per_case": 1,
                "count": 1,
            }
        ]
    )
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["parcel"]["lines"] == []
    not_connected_parcel_errors = [
        e
        for e in body["errors"]
        if e["mode"] == "parcel" and e["provider"] is None and e["code"] == "not_connected"
    ]
    assert len(not_connected_parcel_errors) == 1


def test_quote_freight_parcel_mode_connected_has_no_not_connected_error(quotes_client):
    """R19's error is only added when nothing produced a parcel line --
    a connected fake provider must not also get a spurious not_connected."""
    _connect_fake(quotes_client)
    req = _freight_req(
        parcel_packages=[
            {
                "ref": "p1",
                "length_mm": 100,
                "width_mm": 100,
                "height_mm": 100,
                "weight_kg": 1,
                "units_per_case": 1,
                "count": 1,
            }
        ]
    )
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["parcel"]["lines"] != []
    assert not any(e["mode"] == "parcel" and e["code"] == "not_connected" for e in body["errors"])


# --- freight validation (422) -------------------------------------------------


def test_quote_freight_rejects_bad_accessorial(quotes_client):
    req = _freight_req()
    req["lane"]["accessorials"] = ["teleport"]
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"][:3] == ["body", "lane", "accessorials"]


def test_quote_freight_rejects_over_20_lines(quotes_client):
    req = _freight_req(
        handling_units=[
            {
                "ref": f"B{i}",
                "length_mm": 1000,
                "width_mm": 1000,
                "height_mm": 500,
                "weight_kg": 50,
                "count": 1,
            }
            for i in range(21)
        ]
    )
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "handling_units"]


def test_quote_freight_rejects_count_sum_over_2000(quotes_client):
    req = _freight_req(
        handling_units=[
            {
                "ref": "B1",
                "length_mm": 1000,
                "width_mm": 1000,
                "height_mm": 500,
                "weight_kg": 50,
                "count": 1001,
            },
            {
                "ref": "B2",
                "length_mm": 1000,
                "width_mm": 1000,
                "height_mm": 500,
                "weight_kg": 50,
                "count": 1000,
            },
        ]
    )
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "handling_units"]


def test_quote_freight_rejects_parcel_packages_over_10(quotes_client):
    req = _freight_req(
        parcel_packages=[
            {
                "ref": f"p{i}",
                "length_mm": 100,
                "width_mm": 100,
                "height_mm": 100,
                "weight_kg": 1,
                "units_per_case": 1,
                "count": 1,
            }
            for i in range(11)
        ]
    )
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "parcel_packages"]


def test_quote_freight_rejects_parcel_cases_over_200(quotes_client):
    req = _freight_req(
        parcel_packages=[
            {
                "ref": "p1",
                "length_mm": 100,
                "width_mm": 100,
                "height_mm": 100,
                "weight_kg": 1,
                "units_per_case": 1,
                "count": 150,
            },
            {
                "ref": "p2",
                "length_mm": 100,
                "width_mm": 100,
                "height_mm": 100,
                "weight_kg": 1,
                "units_per_case": 1,
                "count": 100,
            },
        ]
    )
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "parcel_packages"]


def test_quote_freight_pickup_date_before_window_422(quotes_client):
    req = _freight_req()
    req["lane"]["pickup_date"] = (TODAY - timedelta(days=1)).isoformat()
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "lane", "pickup_date"]


def test_quote_freight_pickup_date_after_window_422(quotes_client):
    req = _freight_req()
    req["lane"]["pickup_date"] = (TODAY + timedelta(days=31)).isoformat()
    r = quotes_client.post("/api/quotes/freight", json=req, headers=JSON_HEADERS)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "lane", "pickup_date"]


# --- Origin guard --------------------------------------------------------------


def test_quote_freight_origin_missing_403(quotes_client):
    r = quotes_client.post(
        "/api/quotes/freight", json=_freight_req(), headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 403


def test_quote_freight_origin_foreign_403(quotes_client):
    r = quotes_client.post(
        "/api/quotes/freight",
        json=_freight_req(),
        headers={"Origin": "https://evil.example", "Content-Type": "application/json"},
    )
    assert r.status_code == 403


# --- quotes_busy -> 429 --------------------------------------------------------


def test_quote_freight_busy_returns_429(quotes_client):
    _connect_fake(quotes_client)
    import threading

    original = engine._SEMAPHORE
    engine._SEMAPHORE = threading.BoundedSemaphore(1)
    engine._SEMAPHORE.acquire()
    try:
        r = quotes_client.post("/api/quotes/freight", json=_freight_req(), headers=JSON_HEADERS)
        assert r.status_code == 429
        assert r.json() == {"error": "quotes_busy"}
    finally:
        engine._SEMAPHORE = original
