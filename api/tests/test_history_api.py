"""`/api/lanes` and `/api/quotes/history...` (Phase 6 task 8; spec §6)."""

import json
import uuid

import pytest
from fastapi.testclient import TestClient
from palletopt_api import db
from palletopt_api.main import create_app
from palletopt_api.quotes.credentials import FileCredentialStore
from palletopt_api.quotes.types import StoredCredential

ORIGIN = "http://localhost:5173"
JSON_HEADERS = {"Origin": ORIGIN, "Content-Type": "application/json"}


@pytest.fixture
def history_client(tmp_path, monkeypatch):
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    app = create_app(tmp_path / "t.db")
    client = TestClient(app, raise_server_exceptions=False)
    client.db_path = app.state.db_path  # for tests that write rows directly
    return client


def _conn(client):
    return db.connect(client.db_path)


def _parcel_response(quoted_at: str, packages: list[dict]) -> dict:
    return {
        "schema_version": 1,
        "quoted_at": quoted_at,
        "lane": {"from_zip": "90210", "to_zip": "10001", "residential": False},
        "packages": packages,
        "errors": [],
        "meta": {"timings_ms": {}},
    }


def _line(
    provider="fake",
    carrier="FakeCarrier",
    service_code="GROUND",
    service_name="Ground",
    amount_cents=820,
    currency="USD",
    transit_days=3,
    rate_kind="account",
    environment="test",
    basis="quoted",
    package_ref=None,
    quote_id=None,
) -> dict:
    return {
        "provider": provider,
        "carrier": carrier,
        "service_code": service_code,
        "service_name": service_name,
        "amount_cents": amount_cents,
        "currency": currency,
        "transit_days": transit_days,
        "delivery_date": None,
        "rate_kind": rate_kind,
        "environment": environment,
        "billable_weight_lb": None,
        "quote_id": quote_id,
        "expires_at": None,
        "package_ref": package_ref,
        "notes": [],
        "basis": basis,
    }


def _insert_history(
    client,
    *,
    org_id="local",
    tool="case",
    kind="parcel",
    created_at,
    request_body,
    response_body,
):
    with _conn(client) as conn:
        db.insert_quote_history(
            conn,
            {
                "id": uuid.uuid4().hex,
                "org_id": org_id,
                "created_at": created_at,
                "tool": tool,
                "kind": kind,
                "request_json": json.dumps(request_body),
                "response_json": json.dumps(response_body),
            },
        )


def _request_body(from_zip="90210", to_zip="10001") -> dict:
    return {"lane": {"from_zip": from_zip, "to_zip": to_zip}}


# --- saved lanes: CRUD -------------------------------------------------------


def test_create_then_list_lane(history_client):
    r = history_client.post(
        "/api/lanes",
        json={"name": "LA to NYC", "from_zip": "90210", "to_zip": "10001"},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "LA to NYC"
    assert body["from_zip"] == "90210"
    assert body["to_zip"] == "10001"
    assert body["residential"] is False
    assert body["accessorials"] == []
    assert "id" in body and "created_at" in body

    listed = history_client.get("/api/lanes", headers={"Origin": ORIGIN}).json()
    assert len(listed) == 1
    assert listed[0]["id"] == body["id"]


def test_create_lane_with_accessorials_and_residential(history_client):
    r = history_client.post(
        "/api/lanes",
        json={
            "name": "Home run",
            "from_zip": "90210",
            "to_zip": "10001",
            "residential": True,
            "accessorials": ["liftgate_delivery", "appointment"],
        },
        headers=JSON_HEADERS,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["residential"] is True
    assert body["accessorials"] == ["liftgate_delivery", "appointment"]


def test_duplicate_lane_name_is_409(history_client):
    history_client.post(
        "/api/lanes", json={"name": "Dup", "from_zip": "90210", "to_zip": "10001"}, headers=JSON_HEADERS
    )
    r = history_client.post(
        "/api/lanes", json={"name": "Dup", "from_zip": "11111", "to_zip": "22222"}, headers=JSON_HEADERS
    )
    assert r.status_code == 409
    assert r.json() == {"error": "duplicate_lane_name"}


def test_delete_lane_then_404_on_redelete(history_client):
    created = history_client.post(
        "/api/lanes", json={"name": "Gone", "from_zip": "90210", "to_zip": "10001"}, headers=JSON_HEADERS
    ).json()
    r1 = history_client.delete(f"/api/lanes/{created['id']}", headers={"Origin": ORIGIN})
    assert r1.status_code == 204

    assert history_client.get("/api/lanes", headers={"Origin": ORIGIN}).json() == []

    r2 = history_client.delete(f"/api/lanes/{created['id']}", headers={"Origin": ORIGIN})
    assert r2.status_code == 404
    assert r2.json() == {"error": "not_found"}


def test_delete_unknown_lane_is_404(history_client):
    r = history_client.delete("/api/lanes/does-not-exist", headers={"Origin": ORIGIN})
    assert r.status_code == 404


def test_lanes_are_scoped_per_org(history_client):
    with _conn(history_client) as conn:
        db.insert_lane(
            conn,
            {
                "id": "other-org-lane",
                "org_id": "other-org",
                "name": "Not mine",
                "lane_json": json.dumps({"from_zip": "90210", "to_zip": "10001", "residential": False}),
                "created_at": "2026-01-01T00:00:00Z",
            },
        )
    assert history_client.get("/api/lanes", headers={"Origin": ORIGIN}).json() == []


# --- saved lanes: Origin guard -----------------------------------------------


def test_lanes_get_is_lenient_origin(history_client):
    assert history_client.get("/api/lanes", headers={}).status_code == 200
    assert history_client.get("/api/lanes", headers={"Origin": "null"}).status_code == 403
    assert history_client.get("/api/lanes", headers={"Origin": "https://evil.example"}).status_code == 403
    assert history_client.get("/api/lanes", headers={"Origin": ORIGIN}).status_code == 200


@pytest.mark.parametrize("origin", [None, "null", "https://evil.example"])
def test_lanes_post_strict_origin(history_client, origin):
    headers = {"Content-Type": "application/json"}
    if origin is not None:
        headers["Origin"] = origin
    r = history_client.post(
        "/api/lanes", json={"name": "X", "from_zip": "90210", "to_zip": "10001"}, headers=headers
    )
    assert r.status_code == 403


@pytest.mark.parametrize("origin", [None, "null", "https://evil.example"])
def test_lanes_delete_strict_origin(history_client, origin):
    headers = {} if origin is None else {"Origin": origin}
    r = history_client.delete("/api/lanes/whatever", headers=headers)
    assert r.status_code == 403


# --- quote history: list / summary / get / clear -----------------------------


def test_history_list_summary_parcel(history_client):
    response_body = _parcel_response(
        "2026-01-01T00:00:00Z",
        [
            {
                "ref": "box-a",
                "units_per_case": 4,
                "estimate": {},
                "lines": [
                    _line(provider="fake", amount_cents=900),
                    _line(provider="other", amount_cents=820),
                ],
                "cheapest": {"line_index": 0, "cost_per_unit_cents": 205},
            }
        ],
    )
    _insert_history(
        history_client,
        created_at="2026-01-01T00:00:00Z",
        request_body=_request_body(),
        response_body=response_body,
    )
    page = history_client.get("/api/quotes/history", headers={"Origin": ORIGIN}).json()
    assert page["total"] == 1
    item = page["items"][0]
    assert item["kind"] == "parcel"
    assert item["tool"] == "case"
    assert item["from_zip"] == "90210"
    assert item["to_zip"] == "10001"
    assert item["cheapest_cents"] == 820
    assert item["providers"] == ["fake", "other"]


def test_history_list_summary_freight(history_client):
    response_body = {
        "schema_version": 1,
        "quoted_at": "2026-01-02T00:00:00Z",
        "lane": {"from_zip": "30301", "to_zip": "60601"},
        "estimate": {"handling_units": [], "shipment": {}},
        "ltl": [_line(provider="ltl-co", amount_cents=50000)],
        "ftl": [_line(provider="ftl-co", amount_cents=120000)],
        "parcel": {
            "lines": [_line(provider="parcel-co", amount_cents=1500, package_ref="case-1")],
            "total_cents": 1500,
            "count_note": "1 x single-parcel rate (estimate)",
        },
        "compare": [],
        "errors": [],
        "meta": {"timings_ms": {}},
    }
    _insert_history(
        history_client,
        kind="freight",
        tool="pallet",
        created_at="2026-01-02T00:00:00Z",
        request_body=_request_body(from_zip="30301", to_zip="60601"),
        response_body=response_body,
    )
    page = history_client.get("/api/quotes/history", headers={"Origin": ORIGIN}).json()
    item = page["items"][0]
    assert item["kind"] == "freight"
    assert item["tool"] == "pallet"
    assert item["cheapest_cents"] == 1500
    assert item["providers"] == ["ftl-co", "ltl-co", "parcel-co"]


def test_history_list_empty_entry_has_null_cheapest(history_client):
    response_body = _parcel_response(
        "2026-01-03T00:00:00Z",
        [{"ref": "box-a", "units_per_case": 1, "estimate": {}, "lines": [], "cheapest": None}],
    )
    _insert_history(
        history_client,
        created_at="2026-01-03T00:00:00Z",
        request_body=_request_body(),
        response_body=response_body,
    )
    item = history_client.get("/api/quotes/history", headers={"Origin": ORIGIN}).json()["items"][0]
    assert item["cheapest_cents"] is None
    assert item["providers"] == []


def test_history_list_newest_first_and_pagination(history_client):
    for i in range(5):
        _insert_history(
            history_client,
            created_at=f"2026-01-0{i + 1}T00:00:00Z",
            request_body=_request_body(),
            response_body=_parcel_response(f"2026-01-0{i + 1}T00:00:00Z", []),
        )
    page1 = history_client.get("/api/quotes/history?limit=2&offset=0", headers={"Origin": ORIGIN}).json()
    assert page1["total"] == 5
    assert [item["created_at"] for item in page1["items"]] == ["2026-01-05T00:00:00Z", "2026-01-04T00:00:00Z"]

    page2 = history_client.get("/api/quotes/history?limit=2&offset=2", headers={"Origin": ORIGIN}).json()
    assert [item["created_at"] for item in page2["items"]] == ["2026-01-03T00:00:00Z", "2026-01-02T00:00:00Z"]


@pytest.mark.parametrize("params", ["limit=0", "limit=201", "offset=-1"])
def test_history_list_rejects_out_of_range_params(history_client, params):
    r = history_client.get(f"/api/quotes/history?{params}", headers={"Origin": ORIGIN})
    assert r.status_code == 422


def test_history_get_full_entry(history_client):
    response_body = _parcel_response("2026-01-01T00:00:00Z", [])
    request_body = _request_body()
    entry_id = uuid.uuid4().hex
    with _conn(history_client) as conn:
        db.insert_quote_history(
            conn,
            {
                "id": entry_id,
                "org_id": "local",
                "created_at": "2026-01-01T00:00:00Z",
                "tool": "mixed",
                "kind": "parcel",
                "request_json": json.dumps(request_body),
                "response_json": json.dumps(response_body),
            },
        )
    r = history_client.get(f"/api/quotes/history/{entry_id}", headers={"Origin": ORIGIN})
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == entry_id
    assert body["tool"] == "mixed"
    assert body["kind"] == "parcel"
    assert body["request"] == request_body
    assert body["response"] == response_body


def test_history_get_unknown_is_404(history_client):
    r = history_client.get("/api/quotes/history/does-not-exist", headers={"Origin": ORIGIN})
    assert r.status_code == 404
    assert r.json() == {"error": "not_found"}


def test_history_is_scoped_per_org(history_client):
    with _conn(history_client) as conn:
        db.insert_quote_history(
            conn,
            {
                "id": "other-org-entry",
                "org_id": "other-org",
                "created_at": "2026-01-01T00:00:00Z",
                "tool": "case",
                "kind": "parcel",
                "request_json": json.dumps(_request_body()),
                "response_json": json.dumps(_parcel_response("2026-01-01T00:00:00Z", [])),
            },
        )
    page = history_client.get("/api/quotes/history", headers={"Origin": ORIGIN}).json()
    assert page["total"] == 0
    r = history_client.get("/api/quotes/history/other-org-entry", headers={"Origin": ORIGIN})
    assert r.status_code == 404


def test_clear_history_returns_deleted_count(history_client):
    for i in range(3):
        _insert_history(
            history_client,
            created_at=f"2026-01-0{i + 1}T00:00:00Z",
            request_body=_request_body(),
            response_body=_parcel_response(f"2026-01-0{i + 1}T00:00:00Z", []),
        )
    r = history_client.delete("/api/quotes/history", headers={"Origin": ORIGIN})
    assert r.status_code == 200
    assert r.json() == {"deleted": 3}
    assert history_client.get("/api/quotes/history", headers={"Origin": ORIGIN}).json()["total"] == 0


# --- quote history: Origin guard ---------------------------------------------


def test_history_list_and_get_and_csv_are_lenient_origin(history_client):
    for path in ("/api/quotes/history", "/api/quotes/history.csv"):
        assert history_client.get(path, headers={}).status_code == 200
        assert history_client.get(path, headers={"Origin": "null"}).status_code == 403
        assert history_client.get(path, headers={"Origin": "https://evil.example"}).status_code == 403
        assert history_client.get(path, headers={"Origin": ORIGIN}).status_code == 200


@pytest.mark.parametrize("origin", [None, "null", "https://evil.example"])
def test_history_delete_strict_origin(history_client, origin):
    headers = {} if origin is None else {"Origin": origin}
    r = history_client.delete("/api/quotes/history", headers=headers)
    assert r.status_code == 403


# --- quote history: pruning (via the API's read path) ------------------------


def test_pruning_to_500_via_api_list(history_client):
    with _conn(history_client) as conn:
        for i in range(505):
            db.insert_quote_history(
                conn,
                {
                    "id": f"row-{i:04d}",
                    "org_id": "local",
                    "created_at": f"2026-01-01T00:{i // 60:02d}:{i % 60:02d}Z",
                    "tool": "case",
                    "kind": "parcel",
                    "request_json": json.dumps(_request_body()),
                    "response_json": json.dumps(_parcel_response("2026-01-01T00:00:00Z", [])),
                },
            )
    page = history_client.get("/api/quotes/history?limit=1", headers={"Origin": ORIGIN}).json()
    assert page["total"] == 500


# --- CSV export ---------------------------------------------------------------


def _csv_rows(text: str) -> list[list[str]]:
    import csv
    import io

    return list(csv.reader(io.StringIO(text)))


def test_csv_header_exact(history_client):
    r = history_client.get("/api/quotes/history.csv", headers={"Origin": ORIGIN})
    rows = _csv_rows(r.text)
    assert rows[0] == [
        "quoted_at",
        "tool",
        "kind",
        "from_zip",
        "to_zip",
        "provider",
        "carrier",
        "service_name",
        "amount_usd",
        "currency",
        "transit_days",
        "rate_kind",
        "basis",
        "environment",
        "package_ref",
        "quote_id",
    ]


def test_csv_content_type_and_disposition(history_client):
    r = history_client.get("/api/quotes/history.csv", headers={"Origin": ORIGIN})
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"] == "attachment; filename=quote-history.csv"


def test_csv_parcel_and_freight_rows_and_amount_formatting(history_client):
    _insert_history(
        history_client,
        tool="case",
        kind="parcel",
        created_at="2026-01-01T00:00:00Z",
        request_body=_request_body(),
        response_body=_parcel_response(
            "2026-01-01T00:00:00Z",
            [
                {
                    "ref": "box-a",
                    "units_per_case": 4,
                    "estimate": {},
                    "lines": [_line(provider="fake", amount_cents=820, quote_id="q1")],
                    "cheapest": None,
                }
            ],
        ),
    )
    _insert_history(
        history_client,
        tool="pallet",
        kind="freight",
        created_at="2026-01-02T00:00:00Z",
        request_body=_request_body(from_zip="30301", to_zip="60601"),
        response_body={
            "schema_version": 1,
            "quoted_at": "2026-01-02T00:00:00Z",
            "lane": {"from_zip": "30301", "to_zip": "60601"},
            "estimate": {"handling_units": [], "shipment": {}},
            "ltl": [_line(provider="ltl-co", amount_cents=123405, quote_id="q2")],
            "ftl": [],
            "parcel": None,
            "compare": [],
            "errors": [],
            "meta": {"timings_ms": {}},
        },
    )
    r = history_client.get("/api/quotes/history.csv", headers={"Origin": ORIGIN})
    rows = _csv_rows(r.text)
    data_rows = rows[1:]
    assert len(data_rows) == 2

    # Newest entry (freight, 01-02) first.
    freight_row = data_rows[0]
    assert freight_row[0] == "2026-01-02T00:00:00Z"
    assert freight_row[1] == "pallet"
    assert freight_row[2] == "freight"
    assert freight_row[3] == "30301"
    assert freight_row[4] == "60601"
    assert freight_row[8] == "1234.05"
    assert freight_row[15] == "q2"

    parcel_row = data_rows[1]
    assert parcel_row[0] == "2026-01-01T00:00:00Z"
    assert parcel_row[1] == "case"
    assert parcel_row[2] == "parcel"
    assert parcel_row[3] == "90210"
    assert parcel_row[4] == "10001"
    assert parcel_row[8] == "8.20"
    assert parcel_row[14] == "box-a"  # package_ref fallback from the package's own ref
    assert parcel_row[15] == "q1"


def test_csv_formula_injection_guard(history_client):
    _insert_history(
        history_client,
        created_at="2026-01-01T00:00:00Z",
        request_body=_request_body(),
        response_body=_parcel_response(
            "2026-01-01T00:00:00Z",
            [
                {
                    "ref": "=SUM(1)",
                    "units_per_case": 1,
                    "estimate": {},
                    "lines": [
                        _line(service_name="+1", package_ref="-1"),
                        _line(service_name="@x", carrier="=cmd|'/c calc'"),
                    ],
                    "cheapest": None,
                }
            ],
        ),
    )
    r = history_client.get("/api/quotes/history.csv", headers={"Origin": ORIGIN})
    rows = _csv_rows(r.text)
    data_rows = rows[1:]
    assert len(data_rows) == 2

    row1 = data_rows[0]
    assert row1[7] == "'+1"  # service_name
    assert row1[14] == "'-1"  # package_ref fallback is '-1', also guarded

    row2 = data_rows[1]
    assert row2[6] == "'=cmd|'/c calc'"  # carrier
    assert row2[7] == "'@x"  # service_name


def test_csv_empty_history_is_header_only(history_client):
    r = history_client.get("/api/quotes/history.csv", headers={"Origin": ORIGIN})
    rows = _csv_rows(r.text)
    assert len(rows) == 1


# --- credentials never leak into history --------------------------------------


def test_history_never_reads_credentials(history_client):
    secret = f"EZTK_fake_{uuid.uuid4().hex}"
    store = FileCredentialStore(history_client.app.state.credentials_path)
    store.put(
        "local",
        "easypost",
        StoredCredential(
            provider="easypost",
            environment="test",
            fields={"api_key": secret},
            secret_fields=frozenset({"api_key"}),
        ),
    )
    _insert_history(
        history_client,
        created_at="2026-01-01T00:00:00Z",
        request_body=_request_body(),
        response_body=_parcel_response(
            "2026-01-01T00:00:00Z",
            [
                {
                    "ref": "box-a",
                    "units_per_case": 1,
                    "estimate": {},
                    "lines": [_line(provider="easypost", amount_cents=500)],
                    "cheapest": None,
                }
            ],
        ),
    )
    list_body = history_client.get("/api/quotes/history", headers={"Origin": ORIGIN}).text
    csv_body = history_client.get("/api/quotes/history.csv", headers={"Origin": ORIGIN}).text
    entry_id = None
    with _conn(history_client) as conn:
        (row,) = db.list_quote_history(conn, "local", 1, 0)
        entry_id = row["id"]
    entry_body = history_client.get(f"/api/quotes/history/{entry_id}", headers={"Origin": ORIGIN}).text

    assert secret not in list_body
    assert secret not in csv_body
    assert secret not in entry_body
