"""`/api/carriers` routes (Phase 6 task 4; spec §3.3, A-I1, A-I2, A-I6, A-I7, P-C3).

`POST /api/carriers/{provider}/test` is Task 7's (controller ruling R1);
not covered here.
"""

import json
import logging
import uuid

import pytest
from fastapi.testclient import TestClient
from palletopt_api.main import create_app

ORIGIN = "http://localhost:5173"
JSON_HEADERS = {"Origin": ORIGIN, "Content-Type": "application/json"}


@pytest.fixture
def carriers_client(tmp_path, monkeypatch):
    """A fresh app with its own credentials file and DB, fake provider on
    (env is read once at `create_app` construction, per main.py)."""
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    app = create_app(tmp_path / "t.db")
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def carriers_client_no_fake(tmp_path, monkeypatch):
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    monkeypatch.delenv("PALLETOPT_QUOTES_FAKE", raising=False)
    app = create_app(tmp_path / "t.db")
    return TestClient(app, raise_server_exceptions=False)


def _get(client, headers=None):
    return client.get("/api/carriers", headers=headers if headers is not None else {"Origin": ORIGIN})


def _by_provider(rows: list[dict]) -> dict[str, dict]:
    return {r["provider"]: r for r in rows}


# --- GET -----------------------------------------------------------------


def test_get_lists_all_providers_unconnected_by_default(carriers_client):
    rows = _by_provider(_get(carriers_client).json())
    assert set(rows) == {"easypost", "usps", "fedex", "loadsmart", "fake"}
    for row in rows.values():
        assert row["connected"] is False
        assert row["environment"] is None
        assert row["hint"] is None
        assert row["fields_set"] == []
        assert row["last_test"] is None


def test_get_reports_gates_for_fedex_ltl_and_loadsmart_ftl(carriers_client):
    rows = _by_provider(_get(carriers_client).json())
    assert rows["fedex"]["gates"] == {"ltl": "FedEx Freight: available after connection setup"}
    assert rows["loadsmart"]["gates"] == {
        "ftl": "Live truckload quotes: available after Loadsmart API access"
    }
    assert rows["easypost"]["gates"] == {}


def test_fake_provider_only_listed_when_flag_set(carriers_client_no_fake):
    rows = _by_provider(_get(carriers_client_no_fake).json())
    assert "fake" not in rows
    assert set(rows) == {"easypost", "usps", "fedex", "loadsmart"}


# --- PUT -----------------------------------------------------------------


def test_put_then_get_shows_hint_not_secret(carriers_client):
    secret = f"EZTK_fake_{uuid.uuid4().hex}"
    r = carriers_client.put(
        "/api/carriers/easypost",
        json={"environment": "test", "fields": {"api_key": secret}},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 200
    row = r.json()
    assert row["connected"] is True
    assert row["environment"] == "test"
    assert row["hint"] == secret[-4:]
    assert row["fields_set"] == ["api_key"]
    assert secret not in json.dumps(row)

    row2 = _by_provider(_get(carriers_client).json())["easypost"]
    assert row2["hint"] == secret[-4:]
    assert secret not in json.dumps(row2)


def test_put_omitted_secret_field_keeps_stored_value(carriers_client):
    secret = f"client_secret_fake_{uuid.uuid4().hex}"
    carriers_client.put(
        "/api/carriers/usps",
        json={
            "environment": "test",
            "fields": {"client_id": "c1", "client_secret": secret},
        },
        headers=JSON_HEADERS,
    )
    # Edit only client_id; secret omitted entirely from `fields`.
    r = carriers_client.put(
        "/api/carriers/usps",
        json={"environment": "test", "fields": {"client_id": "c2"}},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 200
    assert r.json()["hint"] == secret[-4:]


def test_put_empty_string_secret_keeps_stored_value(carriers_client):
    secret = f"client_secret_fake_{uuid.uuid4().hex}"
    carriers_client.put(
        "/api/carriers/usps",
        json={"environment": "test", "fields": {"client_id": "c1", "client_secret": secret}},
        headers=JSON_HEADERS,
    )
    # Secret sent as "" (the UI's write-only field, left untouched).
    r = carriers_client.put(
        "/api/carriers/usps",
        json={"environment": "test", "fields": {"client_id": "c1", "client_secret": ""}},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 200
    assert r.json()["hint"] == secret[-4:]


def test_put_environment_switch_keeps_fields(carriers_client):
    secret = f"EZTK_fake_{uuid.uuid4().hex}"
    carriers_client.put(
        "/api/carriers/easypost",
        json={"environment": "test", "fields": {"api_key": secret}},
        headers=JSON_HEADERS,
    )
    r = carriers_client.put(
        "/api/carriers/easypost",
        json={"environment": "production", "fields": {}},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 200
    row = r.json()
    assert row["environment"] == "production"
    assert row["hint"] == secret[-4:]
    assert row["fields_set"] == ["api_key"]


def test_put_unknown_provider_is_404(carriers_client):
    r = carriers_client.put(
        "/api/carriers/dhl",
        json={"environment": "test", "fields": {}},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 404
    assert r.json() == {"error": "unknown_provider"}


def test_put_unknown_field_is_422(carriers_client):
    r = carriers_client.put(
        "/api/carriers/easypost",
        json={"environment": "test", "fields": {"api_key": "x", "surprise_field": "y"}},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 422
    locs = [e["loc"] for e in r.json()["detail"]]
    assert ["body", "fields", "surprise_field"] in locs


def test_put_missing_required_field_is_422(carriers_client):
    r = carriers_client.put(
        "/api/carriers/usps",
        json={"environment": "test", "fields": {"client_id": "c1"}},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 422
    locs = [e["loc"] for e in r.json()["detail"]]
    assert ["body", "fields", "client_secret"] in locs


def test_put_required_field_still_missing_after_merge_when_never_set(carriers_client):
    # fedex requires client_id, client_secret, account_number;
    # freight_account_number is optional.
    r = carriers_client.put(
        "/api/carriers/fedex",
        json={
            "environment": "test",
            "fields": {"client_id": "c1", "client_secret": "s1"},
        },
        headers=JSON_HEADERS,
    )
    assert r.status_code == 422
    locs = [e["loc"] for e in r.json()["detail"]]
    assert ["body", "fields", "account_number"] in locs


# --- DELETE ----------------------------------------------------------------


def test_delete_is_204_and_idempotent(carriers_client):
    carriers_client.put(
        "/api/carriers/easypost",
        json={"environment": "test", "fields": {"api_key": "x"}},
        headers=JSON_HEADERS,
    )
    r1 = carriers_client.delete("/api/carriers/easypost", headers={"Origin": ORIGIN})
    assert r1.status_code == 204
    r2 = carriers_client.delete("/api/carriers/easypost", headers={"Origin": ORIGIN})
    assert r2.status_code == 204

    row = _by_provider(_get(carriers_client).json())["easypost"]
    assert row["connected"] is False


def test_delete_unknown_provider_is_also_204(carriers_client):
    r = carriers_client.delete("/api/carriers/dhl", headers={"Origin": ORIGIN})
    assert r.status_code == 204


# --- Origin guard ------------------------------------------------------------


def test_get_allows_missing_origin_but_rejects_present_foreign_or_null(carriers_client):
    assert _get(carriers_client, headers={}).status_code == 200
    assert _get(carriers_client, headers={"Origin": "null"}).status_code == 403
    assert _get(carriers_client, headers={"Origin": "https://evil.example"}).status_code == 403
    assert _get(carriers_client, headers={"Origin": ORIGIN}).status_code == 200


@pytest.mark.parametrize(
    "origin",
    [None, "null", "https://evil.example", "http://localhost:5173/"],
)
def test_put_rejects_missing_null_foreign_and_trailing_slash_origin(carriers_client, origin):
    headers = {"Content-Type": "application/json"}
    if origin is not None:
        headers["Origin"] = origin
    r = carriers_client.put(
        "/api/carriers/easypost",
        json={"environment": "test", "fields": {"api_key": "x"}},
        headers=headers,
    )
    assert r.status_code == 403


@pytest.mark.parametrize(
    "origin",
    [None, "null", "https://evil.example", "http://localhost:5173/"],
)
def test_delete_rejects_missing_null_foreign_and_trailing_slash_origin(carriers_client, origin):
    headers = {} if origin is None else {"Origin": origin}
    r = carriers_client.delete("/api/carriers/easypost", headers=headers)
    assert r.status_code == 403


def test_put_requires_json_content_type(carriers_client):
    r = carriers_client.put(
        "/api/carriers/easypost",
        content=b"environment=test",
        headers={"Origin": ORIGIN, "Content-Type": "text/plain"},
    )
    assert r.status_code == 415


# --- Leak sweep --------------------------------------------------------------


def test_secrets_never_leak_to_get_errors_logs_or_other_files(tmp_path, monkeypatch, caplog):
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    app = create_app(tmp_path / "t.db")
    client = TestClient(app, raise_server_exceptions=False)

    secrets = {
        "easypost": f"EZTK_fake_{uuid.uuid4().hex}",
        "usps": f"client_secret_fake_{uuid.uuid4().hex}",
        "fedex": f"client_secret_fake_{uuid.uuid4().hex}",
        "loadsmart": f"client_secret_fake_{uuid.uuid4().hex}",
    }

    with caplog.at_level(logging.DEBUG):
        client.put(
            "/api/carriers/easypost",
            json={"environment": "test", "fields": {"api_key": secrets["easypost"]}},
            headers=JSON_HEADERS,
        )
        client.put(
            "/api/carriers/usps",
            json={
                "environment": "test",
                "fields": {"client_id": "c1", "client_secret": secrets["usps"]},
            },
            headers=JSON_HEADERS,
        )
        client.put(
            "/api/carriers/fedex",
            json={
                "environment": "test",
                "fields": {
                    "client_id": "c1",
                    "client_secret": secrets["fedex"],
                    "account_number": "a1",
                },
            },
            headers=JSON_HEADERS,
        )
        client.put(
            "/api/carriers/loadsmart",
            json={
                "environment": "test",
                "fields": {"client_id": "c1", "client_secret": secrets["loadsmart"]},
            },
            headers=JSON_HEADERS,
        )

        get_body = _get(client).text
        for secret in secrets.values():
            assert secret not in get_body

        # Trigger a 404 and a couple of 422s with the same secrets nearby.
        err_404 = client.put(
            "/api/carriers/dhl",
            json={"environment": "test", "fields": {"api_key": secrets["easypost"]}},
            headers=JSON_HEADERS,
        )
        err_422_unknown = client.put(
            "/api/carriers/easypost",
            json={"environment": "test", "fields": {"api_key": secrets["easypost"], "bogus": "y"}},
            headers=JSON_HEADERS,
        )
        err_422_missing = client.put(
            "/api/carriers/usps",
            json={"environment": "test", "fields": {"client_id": "c1", "client_secret": ""}},
            headers=JSON_HEADERS,
        )
        for secret in secrets.values():
            assert secret not in err_404.text
            assert secret not in err_422_unknown.text
            assert secret not in err_422_missing.text

    for record in caplog.records:
        rendered = record.getMessage()
        for secret in secrets.values():
            assert secret not in rendered

    # No file under tmp_path other than the store file itself carries a
    # secret in the clear.
    store_path = tmp_path / "credentials.json"
    for path in tmp_path.rglob("*"):
        if path.is_dir() or path == store_path:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for secret in secrets.values():
            assert secret not in text, f"secret leaked into {path}"

    # The store file legitimately holds them (that's its job).
    store_text = store_path.read_text(encoding="utf-8")
    for secret in secrets.values():
        assert secret in store_text
