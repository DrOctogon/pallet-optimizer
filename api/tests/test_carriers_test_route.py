"""`POST /api/carriers/{provider}/test` (Phase 6 spec §3.3, ruling R1,
task 7) and R6's token-cache clear on `PUT`/`DELETE /api/carriers/{provider}`.
"""

import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from palletopt_api.main import create_app
from palletopt_api.quotes import engine

ORIGIN = "http://localhost:5173"
JSON_HEADERS = {"Origin": ORIGIN, "Content-Type": "application/json"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "credentials.json"))
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    app = create_app(tmp_path / "t.db")
    return TestClient(app, raise_server_exceptions=False)


def _connect_fake(client, secret: str | None = None) -> None:
    r = client.put(
        "/api/carriers/fake",
        json={"environment": "test", "fields": {"api_key": secret or "fake_key"}},
        headers=JSON_HEADERS,
    )
    assert r.status_code == 200


def _connect_loadsmart(client, secret: str | None = None) -> None:
    r = client.put(
        "/api/carriers/loadsmart",
        json={
            "environment": "test",
            "fields": {"client_id": "id1", "client_secret": secret or "ls_secret"},
        },
        headers=JSON_HEADERS,
    )
    assert r.status_code == 200


# --- happy path ----------------------------------------------------------


def test_test_route_ok_for_connected_fake_provider(client):
    _connect_fake(client)
    r = client.post("/api/carriers/fake/test", headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body == {"ok": True, "message": "Fake carrier OK", "mode_reported": None}


def test_test_route_records_last_test(client):
    _connect_fake(client)
    client.post("/api/carriers/fake/test", headers=JSON_HEADERS)
    rows = client.get("/api/carriers", headers={"Origin": ORIGIN}).json()
    fake_row = next(r for r in rows if r["provider"] == "fake")
    assert fake_row["last_test"]["ok"] is True
    assert fake_row["last_test"]["message"] == "Fake carrier OK"


# --- 404 / 409 -------------------------------------------------------------


def test_test_route_unknown_provider_404(client):
    r = client.post("/api/carriers/bogus/test", headers=JSON_HEADERS)
    assert r.status_code == 404
    assert r.json()["error"] == "unknown_provider"


def test_test_route_not_connected_409(client):
    r = client.post("/api/carriers/fake/test", headers=JSON_HEADERS)
    assert r.status_code == 409
    assert r.json()["error"] == "not_connected"


# --- adapter not installed (loadsmart has no adapter module yet) -----------


def test_test_route_adapter_not_installed(client):
    _connect_loadsmart(client)
    r = client.post("/api/carriers/loadsmart/test", headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    assert body["message"] == "adapter not installed"


# --- ProviderError -> ok:false, no secret in the message -------------------


def test_test_route_provider_error_never_leaks_secret(client, monkeypatch):
    secret = f"api_key_fake_{uuid.uuid4().hex}"
    _connect_fake(client, secret=secret)

    from palletopt_api.quotes.errors import ProviderError
    from palletopt_api.quotes.providers.fake import FakeProvider

    def _raise(self, ctx):
        raise ProviderError("auth_failed", "authentication failed")

    monkeypatch.setattr(FakeProvider, "test_connection", _raise)

    r = client.post("/api/carriers/fake/test", headers=JSON_HEADERS)
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is False
    assert body["message"] == "authentication failed"
    assert secret not in r.text


# --- Origin guard (strict, like other secret POSTs) ------------------------


def test_test_route_origin_missing_403(client):
    _connect_fake(client)
    r = client.post("/api/carriers/fake/test", headers={"Content-Type": "application/json"})
    assert r.status_code == 403


def test_test_route_origin_null_403(client):
    _connect_fake(client)
    r = client.post("/api/carriers/fake/test", headers={"Origin": "null", "Content-Type": "application/json"})
    assert r.status_code == 403


def test_test_route_origin_foreign_403(client):
    _connect_fake(client)
    r = client.post(
        "/api/carriers/fake/test",
        headers={"Origin": "https://evil.example", "Content-Type": "application/json"},
    )
    assert r.status_code == 403


# --- R6: token cache cleared on PUT / DELETE --------------------------------


class _TokenCacheSpy:
    def __init__(self):
        self.cleared: list[tuple[str, str]] = []

    def clear(self, org_id: str, provider: str) -> None:
        self.cleared.append((org_id, provider))

    def get(self, org_id, provider, environment, fetch):
        raise AssertionError("not used in this test")


def test_put_carrier_clears_token_cache(client, monkeypatch):
    spy = _TokenCacheSpy()
    monkeypatch.setattr(engine, "_TOKENS", spy)
    _connect_fake(client)
    assert spy.cleared == [("local", "fake")]


def test_delete_carrier_clears_token_cache(client, monkeypatch):
    _connect_fake(client)
    spy = _TokenCacheSpy()
    monkeypatch.setattr(engine, "_TOKENS", spy)
    r = client.delete("/api/carriers/fake", headers={"Origin": ORIGIN})
    assert r.status_code == 204
    assert spy.cleared == [("local", "fake")]


# --- R25 (A2-C1), end to end: a carrier echoing the request/credential ------
# --- back must never surface the secret anywhere downstream -----------------


def _connect_fedex(client, secret: str) -> None:
    r = client.put(
        "/api/carriers/fedex",
        json={
            "environment": "test",
            "fields": {"client_id": "fedex-client-id-l33t", "client_secret": secret, "account_number": "a1"},
        },
        headers=JSON_HEADERS,
    )
    assert r.status_code == 200


def _echoing_fedex_transport(status_code: int) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/token":
            body_text = request.content.decode("utf-8", errors="replace")
            return httpx.Response(
                status_code,
                json={
                    "errors": [{"code": "BAD.CREDS", "message": f"invalid client credentials: {body_text}"}]
                },
            )
        return httpx.Response(200, json={"output": {"rateReplyDetails": []}})

    return httpx.MockTransport(handler)


def test_echoed_secret_never_leaks_via_test_route_credentials_file_or_get_carriers(client):
    secret = f"fedex-client-secret-{uuid.uuid4().hex}"
    _connect_fedex(client, secret)
    client.app.state.quote_transports = {"fedex": _echoing_fedex_transport(401)}

    test_resp = client.post("/api/carriers/fedex/test", headers=JSON_HEADERS)
    assert test_resp.status_code == 200
    assert secret not in test_resp.text

    import json

    credentials_data = json.loads(client.app.state.credentials_path.read_text(encoding="utf-8"))
    last_test_message = credentials_data["local"]["fedex"]["last_test"]["message"]
    assert secret not in last_test_message
    # The store legitimately holds the raw secret in `fields` -- that's
    # its job (credentials.py's own module docstring); only `last_test`
    # (a message string, not a credential) must never carry it.
    assert credentials_data["local"]["fedex"]["fields"]["client_secret"] == secret

    get_resp = client.get("/api/carriers", headers={"Origin": ORIGIN})
    assert secret not in get_resp.text


def test_echoed_secret_never_leaks_via_quote_response_or_history_row(client, tmp_path):
    secret = f"fedex-client-secret-{uuid.uuid4().hex}"
    _connect_fedex(client, secret)
    client.app.state.quote_transports = {"fedex": _echoing_fedex_transport(401)}

    quote_resp = client.post(
        "/api/quotes/parcel",
        json={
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
            "providers": ["fedex"],
        },
        headers=JSON_HEADERS,
    )
    assert quote_resp.status_code == 200
    assert secret not in quote_resp.text

    from palletopt_api import db

    with db.connect(client.app.state.db_path) as conn:
        rows = db.list_quote_history(conn, "local", limit=10, offset=0)
    assert len(rows) == 1
    assert secret not in rows[0]["request_json"]
    assert secret not in rows[0]["response_json"]
