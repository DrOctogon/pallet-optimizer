"""`POST /api/carriers/{provider}/test` (Phase 6 spec §3.3, ruling R1,
task 7) and R6's token-cache clear on `PUT`/`DELETE /api/carriers/{provider}`.
"""

import uuid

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
