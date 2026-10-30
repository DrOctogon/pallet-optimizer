"""Task 0: Phase 6 seams — DB tables, quote models, org seam, Origin guard,
provider registry, credential repr (spec §3.2, §3.3, §4.4, §6)."""

import json
import sqlite3
import uuid
from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from palletopt_api import db
from palletopt_api.quotes import providers
from palletopt_api.quotes.errors import ERROR_CODES, ProviderError
from palletopt_api.quotes.models import QuoteFreightRequest, QuoteParcelRequest
from palletopt_api.quotes.security import (
    DEFAULT_ALLOWED_ORIGINS,
    get_org_id,
    origin_guard,
    parse_allowed_origins,
)
from palletopt_api.quotes.types import PROVIDERS, StoredCredential, provider_infos
from pydantic import ValidationError


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "s.db"
    db.init_db(path)
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    yield c
    c.close()


def _hist(i: int, org: str = "local") -> dict:
    return {
        "id": f"h{i:04d}",
        "org_id": org,
        "created_at": f"2026-10-29T00:{i // 60:02d}:{i % 60:02d}Z",
        "tool": "case",
        "kind": "parcel",
        "request_json": "{}",
        "response_json": "{}",
    }


def test_history_prunes_to_500_per_org(conn):
    for i in range(505):
        db.insert_quote_history(conn, _hist(i))
    db.insert_quote_history(conn, _hist(0, org="other"))
    assert db.count_quote_history(conn, "local") == 500
    assert db.count_quote_history(conn, "other") == 1
    newest = db.list_quote_history(conn, "local", limit=1, offset=0)[0]
    assert newest["id"] == "h0504"
    assert db.get_quote_history(conn, "local", "h0000") is None  # pruned
    assert db.get_quote_history(conn, "local", "h0005")["id"] == "h0005"
    assert db.clear_quote_history(conn, "local") == 500
    assert db.count_quote_history(conn, "other") == 1


# --- R18/M3: same-`created_at` tiebreak is rowid (insertion order), ---------
# --- not `id` (a UUID, not time-ordered) -------------------------------------


def test_history_same_timestamp_tiebreak_is_insertion_order(conn):
    """IDs are intentionally NOT inserted in alphabetical order, so this
    only passes under a rowid (true insertion-order) tiebreak -- an
    `id DESC` tiebreak (the old, wrong behavior) would return them
    sorted by the UUID-shaped id string instead and fail this assertion."""
    ts = "2026-10-29T00:00:00Z"
    for hist_id in ("charlie", "alpha", "bravo"):
        db.insert_quote_history(conn, {**_hist(0, org="local"), "id": hist_id, "created_at": ts})
    rows = db.list_quote_history(conn, "local", limit=5, offset=0)
    assert [r["id"] for r in rows] == ["bravo", "alpha", "charlie"]


def test_history_prune_tiebreak_keeps_newest_insertions_for_same_timestamp(conn, monkeypatch):
    monkeypatch.setattr(db, "QUOTE_HISTORY_KEEP", 2)
    ts = "2026-10-29T00:00:00Z"
    for hist_id in ("charlie", "alpha", "bravo"):
        db.insert_quote_history(conn, {**_hist(0, org="local"), "id": hist_id, "created_at": ts})
    # Keep 2: the pruned one must be the OLDEST insertion ("charlie"),
    # never the alphabetically-smallest ("alpha") -- that's what an
    # `id DESC` tiebreak would have kept/dropped instead.
    remaining = {r["id"] for r in db.list_quote_history(conn, "local", limit=10, offset=0)}
    assert remaining == {"alpha", "bravo"}


def test_lanes_unique_per_org(conn):
    row = {
        "id": "l1",
        "org_id": "local",
        "name": "SB to NYC",
        "lane_json": "{}",
        "created_at": "2026-10-29T00:00:00Z",
    }
    db.insert_lane(conn, row)
    with pytest.raises(db.DuplicateLaneName):
        db.insert_lane(conn, {**row, "id": "l2"})
    db.insert_lane(conn, {**row, "id": "l3", "org_id": "other"})
    assert [r["id"] for r in db.list_lanes(conn, "local")] == ["l1"]
    assert db.delete_lane(conn, "local", "l1") is True
    assert db.delete_lane(conn, "local", "l1") is False


def test_parcel_request_model():
    req = QuoteParcelRequest.model_validate(
        {
            "schema_version": 1,
            "tool": "case",
            "lane": {"from_zip": "93101", "to_zip": "10001-1234"},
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
    )
    assert req.hazmat is False
    with pytest.raises(ValidationError):
        QuoteParcelRequest.model_validate(
            {**req.model_dump(mode="json"), "lane": {"from_zip": "9310", "to_zip": "10001"}}
        )
    with pytest.raises(ValidationError):
        QuoteParcelRequest.model_validate(
            {**req.model_dump(mode="json"), "packages": [req.packages[0].model_dump()] * 6}
        )


def _freight(**over) -> dict:
    base = {
        "schema_version": 1,
        "tool": "mixed",
        "lane": {
            "from_zip": "93101",
            "to_zip": "10001",
            "pickup_date": "2026-11-02",
            "accessorials": ["liftgate_delivery"],
        },
        "handling_units": [
            {
                "ref": "B1",
                "length_mm": 1219.2,
                "width_mm": 1016,
                "height_mm": 550,
                "weight_kg": 99,
                "count": 2,
            }
        ],
        "modes": ["ltl"],
    }
    base.update(over)
    return base


def test_freight_request_model_limits():
    QuoteFreightRequest.model_validate(_freight())
    with pytest.raises(ValidationError) as exc:
        QuoteFreightRequest.model_validate(
            _freight(handling_units=[{**_freight()["handling_units"][0], "count": 1500}] * 2)
        )
    assert exc.value.errors()[0]["loc"] == ("handling_units",)
    with pytest.raises(ValidationError):
        QuoteFreightRequest.model_validate(_freight(modes=["ltl", "ltl"]))
    with pytest.raises(ValidationError):
        QuoteFreightRequest.model_validate(
            _freight(lane={**_freight()["lane"], "accessorials": ["liftgate_delivery", "liftgate_delivery"]})
        )
    with pytest.raises(ValidationError):
        QuoteFreightRequest.model_validate(
            _freight(lane={**_freight()["lane"], "accessorials": ["teleport"]})
        )


def test_provider_error_codes():
    assert {
        "not_connected",
        "provider_not_available",
        "hazmat_unsupported",
        "quotes_busy",
        "timeout",
    } <= ERROR_CODES
    err = ProviderError("invalid_request", "x" * 500, http_status=400)
    assert len(err.message) == 300
    with pytest.raises(ValueError):
        ProviderError("bogus", "m")


def test_stored_credential_repr_masks_secrets():
    secret = f"EZTK_fake_{uuid.uuid4().hex}"
    cred = StoredCredential(
        provider="easypost",
        environment="test",
        fields={"api_key": secret},
        secret_fields=frozenset({"api_key"}),
    )
    assert secret not in repr(cred) and secret not in str(cred)
    assert secret not in f"{cred}"


def test_provider_registry_data():
    assert set(PROVIDERS) == {"easypost", "usps", "fedex", "loadsmart"}
    assert PROVIDERS["fedex"].gated_modes == {"ltl": "FedEx Freight: available after connection setup"}
    assert "loadsmart" in PROVIDERS and "ftl" in PROVIDERS["loadsmart"].gated_modes
    for info in PROVIDERS.values():
        assert info.hint_field in info.secret_fields
        assert set(info.required_fields) <= set(info.fields)
        assert set(info.hosts) == {"test", "production"}
    assert "fake" not in provider_infos(False) and "fake" in provider_infos(True)


def test_quote_parcel_request_rejects_unknown_provider_name():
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
    QuoteParcelRequest.model_validate({**base, "providers": ["easypost", "fake"]})
    with pytest.raises(ValidationError) as exc:
        QuoteParcelRequest.model_validate({**base, "providers": ["easy_post"]})
    assert exc.value.errors()[0]["loc"] == ("providers",)


def test_quote_freight_request_rejects_unknown_provider_name():
    with pytest.raises(ValidationError) as exc:
        QuoteFreightRequest.model_validate(_freight(providers=["dhl_express"]))
    assert exc.value.errors()[0]["loc"] == ("providers",)


def test_fake_provider_only_when_enabled(monkeypatch):
    monkeypatch.delenv("PALLETOPT_QUOTES_FAKE", raising=False)
    assert providers.is_available("fake") is False
    with pytest.raises(KeyError):
        providers.load_provider("fake")
    assert providers.is_available("nonexistent") is False


def _guarded_app(allowed: str | None = None) -> TestClient:
    app = FastAPI()
    app.state.allowed_origins = parse_allowed_origins(allowed)

    @app.post("/x", dependencies=[Depends(origin_guard)])
    def x(org: str = Depends(get_org_id)) -> dict:
        return {"org": org}

    @app.delete("/x", dependencies=[Depends(origin_guard)])
    def dx() -> dict:
        return {"ok": True}

    return TestClient(app)


@pytest.mark.parametrize(
    "headers,status",
    [
        ({}, 403),
        ({"Origin": "null"}, 403),
        ({"Origin": "https://evil.example"}, 403),
        ({"Origin": "http://localhost:5173/"}, 403),
        ({"Origin": "HTTP://LOCALHOST:5173"}, 403),
        ({"Origin": "http://localhost:5173"}, 200),
        ({"Origin": "http://127.0.0.1:5173"}, 200),
    ],
)
def test_origin_guard_default_deny(headers, status):
    r = _guarded_app().post("/x", json={}, headers=headers)
    assert r.status_code == status
    if status == 200:
        assert r.json() == {"org": "local"}


def _request_with_raw_headers(headers: list[tuple[bytes, bytes]], *, method: str = "POST") -> Request:
    """A bare Starlette `Request` with raw (possibly-duplicate) headers --
    `TestClient`/httpx can't be made to send two `Origin` headers (a real
    browser never does either), so R18/M1's repro has to build the ASGI
    scope by hand, exactly like the review's own `Headers(raw=[...])`."""
    app_stub = SimpleNamespace(state=SimpleNamespace(allowed_origins=frozenset(DEFAULT_ALLOWED_ORIGINS)))
    scope = {
        "type": "http",
        "method": method,
        "path": "/x",
        "query_string": b"",
        "headers": headers,
        "app": app_stub,
    }
    return Request(scope)


def test_origin_guard_rejects_two_origin_headers_even_when_first_is_allowed():
    request = _request_with_raw_headers(
        [(b"origin", b"http://localhost:5173"), (b"origin", b"http://evil.example")],
        method="GET",
    )
    with pytest.raises(HTTPException) as exc:
        origin_guard(request)
    assert exc.value.status_code == 403


def test_origin_guard_lenient_rejects_two_origin_headers():
    from palletopt_api.routes_carriers import _origin_guard_lenient

    request = _request_with_raw_headers(
        [(b"origin", b"http://localhost:5173"), (b"origin", b"http://localhost:5173")],
        method="GET",
    )
    with pytest.raises(HTTPException) as exc:
        _origin_guard_lenient(request)
    assert exc.value.status_code == 403


def test_origin_guard_lenient_allows_single_origin_header():
    from palletopt_api.routes_carriers import _origin_guard_lenient

    request = _request_with_raw_headers([(b"origin", b"http://localhost:5173")], method="GET")
    _origin_guard_lenient(request)  # does not raise


def test_origin_guard_requires_json_on_post_but_not_delete():
    c = _guarded_app()
    r = c.post(
        "/x", content=b"a=1", headers={"Origin": "http://localhost:5173", "Content-Type": "text/plain"}
    )
    assert r.status_code == 415
    assert c.delete("/x", headers={"Origin": "http://localhost:5173"}).status_code == 200


def test_allowed_origins_from_env_value():
    c = _guarded_app("http://127.0.0.1:5177, http://x.test/")
    assert c.post("/x", json={}, headers={"Origin": "http://127.0.0.1:5177"}).status_code == 200
    assert c.post("/x", json={}, headers={"Origin": "http://x.test"}).status_code == 200
    assert c.post("/x", json={}, headers={"Origin": "http://localhost:5173"}).status_code == 403


def test_app_wires_phase6_state(tmp_path, monkeypatch):
    from palletopt_api.main import create_app

    monkeypatch.setenv("PALLETOPT_CREDENTIALS", str(tmp_path / "c.json"))
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    app = create_app(tmp_path / "a.db")
    assert app.state.credentials_path == tmp_path / "c.json"
    assert app.state.quotes_fake is True
    assert "http://localhost:5173" in app.state.allowed_origins
    assert json.loads(json.dumps(sorted(app.state.allowed_origins)))
