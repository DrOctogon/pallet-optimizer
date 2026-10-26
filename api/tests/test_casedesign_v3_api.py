"""Tests for `POST /api/case-design` dispatching between Wire Format v2
and v3 on `schema_version` (design spec §4.1, §5, §6.1; task A5).

Request fixtures duplicate `test_casedesign_api.py`'s and
`solver/tests/innerdesign/test_sweep.py`'s/`test_limits.py`'s, per this
repo's test convention (see `test_limits.py`'s docstring).
"""

import copy
import json
from pathlib import Path

import palletopt_api.routes_casedesign as routes_casedesign
import pytest
from palletopt_api import main as api_main
from palletopt_solver.casedesign.models import CaseDesignMeta, CaseDesignResult
from palletopt_solver.innerdesign.models import CaseDesignMetaV3, CaseDesignResultV3


def _v2_request() -> dict:
    """Wire Format v2 request matching spec §1 criterion 1/2's worked
    example (same request as `test_casedesign_api.py::_case_design_request`).
    """
    return {
        "schema_version": 2,
        "mode": "case_design",
        "product": {
            "name": "",
            "length_mm": 100.0,
            "width_mm": 50.0,
            "height_mm": 200.0,
            "weight_kg": 0.5,
            "allowed_upright": ["H"],
        },
        "clearance": {"length_mm": 0.0, "width_mm": 0.0, "height_mm": 0.0},
        "case": {
            "style": "rsc",
            "board": {"key": "c", "name": "C flute single wall", "caliper_mm": 4.0, "grammage_gsm": 481.6},
            "allowances": None,
            "blank": {"joint_mm": 35.0, "flap_gap_mm": 3.0},
            "dividers": {"enabled": False, "thickness_mm": 2.0, "grammage_gsm": 400.0},
            "rounding_mm": 1.0,
            "allowed_upright": ["H"],
        },
        "sizing": {"kind": "search", "counts": [4]},
        "limits": {
            "max_inside_mm": {"length": None, "width": None, "height": None},
            "max_case_gross_kg": None,
            "warn_case_gross_kg": 23.0,
            "max_aspect_ratio": None,
        },
        "library_cases": [],
        "pallet": {
            "name": "GMA 48x40 in",
            "length_mm": 1219.2,
            "width_mm": 1016.0,
            "height_mm": 152.4,
            "weight_kg": 21.8,
        },
        "constraints": {
            "max_load_height_mm": 1524.0,
            "max_gross_weight_kg": 997.9032,
            "max_overhang_mm": {"length": 0.0, "width": 0.0},
            "max_underhang_mm": {"length": None, "width": None},
            "max_layers": None,
        },
    }


def _v3_request_with_inner() -> dict:
    """The v2 request above, promoted to v3 with a Designed inner on SBS
    18pt (same shape as `solver/tests/innerdesign/test_sweep.py::_base`).
    """
    data = copy.deepcopy(_v2_request())
    data["schema_version"] = 3
    data["inner"] = {
        "style": "rte",
        "board": {
            "key": "sbs-18",
            "name": "SBS 18 pt",
            "caliper_mm": 0.457,
            "grammage_gsm": 396.0,
            "derived": False,
        },
        "blank": {"glue_mm": 15.0, "tuck_mm": 15.0},
        "clearance_mm": {"length": 1.0, "width": 1.0, "height": 1.0},
        "allowed_upright": ["H", "W", "L"],
        "sizing": {"kind": "designed", "units_per_inner": [6]},
    }
    return data


def _v3_request_inner_null() -> dict:
    data = copy.deepcopy(_v2_request())
    data["schema_version"] = 3
    data["inner"] = None
    return data


def _without_timings(body: dict) -> dict:
    body = copy.deepcopy(body)
    body["meta"].pop("timings_ms", None)
    return body


def test_malformed_json_returns_422(client):
    response = client.post("/api/case-design", content="{", headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "json_invalid"


def test_openapi_declares_discriminated_request(client):
    operation = client.get("/openapi.json").json()["paths"]["/api/case-design"]["post"]
    schema = operation["requestBody"]["content"]["application/json"]["schema"]
    assert schema["discriminator"]["propertyName"] == "schema_version"
    assert set(schema["discriminator"]["mapping"]) == {"2", "3"}


# --- v2 passthrough ---------------------------------------------------------


def test_v2_request_returns_v2_contract_result(client):
    contract_dir = Path(__file__).resolve().parents[2] / "docs" / "contract"
    request = json.loads((contract_dir / "case-design-request.v2.example.json").read_text())
    expected = json.loads((contract_dir / "case-design-result.v2.example.json").read_text())
    response = client.post("/api/case-design", json=request)
    assert response.status_code == 200
    assert _without_timings(response.json()) == _without_timings(expected)


@pytest.mark.parametrize("payload", [None, [], {}, {"schema_version": 99}])
def test_invalid_union_body_returns_422(client, payload):
    response = client.post(
        "/api/case-design", content=json.dumps(payload), headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422


@pytest.mark.parametrize("version", [2, 3])
def test_solver_failure_uses_existing_error_response(client, monkeypatch, version):
    def fail(inputs, *, executor):
        raise RuntimeError("private failure")

    monkeypatch.setattr(routes_casedesign, "design_cases" if version == 2 else "design_cases_v3", fail)
    payload = _v2_request() if version == 2 else _v3_request_inner_null()
    response = client.post("/api/case-design", json=payload)
    assert response.status_code == 500
    assert response.json() == {"error": "case_design_failed"}


# --- v3 dispatch -------------------------------------------------------------


def test_v3_request_with_inner_returns_schema_version_3(client):
    resp = client.post("/api/case-design", json=_v3_request_with_inner())
    assert resp.status_code == 200
    body = resp.json()
    assert body["schema_version"] == 3
    assert isinstance(body["candidates"], list) and body["candidates"]
    for cand in body["candidates"]:
        assert cand["inner"] is not None
        assert cand["inner"]["style"] == "rte"


def test_v3_request_inner_null_keys_equal_v2(client):
    """§5 Interfaces: a v3 contract-style request with `inner: null`
    returns v3 candidates whose keys equal the v2 result's."""
    v2_resp = client.post("/api/case-design", json=_v2_request())
    assert v2_resp.status_code == 200
    v2_keys = [c["candidate_key"] for c in v2_resp.json()["candidates"]]

    v3_resp = client.post("/api/case-design", json=_v3_request_inner_null())
    assert v3_resp.status_code == 200
    v3_body = v3_resp.json()
    assert v3_body["schema_version"] == 3
    v3_keys = [c["candidate_key"] for c in v3_body["candidates"]]

    assert v3_keys == v2_keys
    for cand in v3_body["candidates"]:
        assert cand["inner"] is None


def test_v3_cap_422_loc_ends_in_inner_sizing(client):
    """§4.6 rejects 49,284 raw combinations before solving.

    The discriminated union adds the v3 tag; the field suffix is stable.
    """
    data = _v3_request_with_inner()
    data["sizing"] = {"kind": "search", "counts": list(range(2, 9))}
    data["product"]["allowed_upright"] = ["H", "W", "L"]
    data["case"]["allowed_upright"] = ["H", "W", "L"]
    data["inner"]["allowed_upright"] = ["H", "W", "L"]
    data["inner"]["sizing"] = {"kind": "designed", "units_per_inner": list(range(2, 9))}

    resp = client.post("/api/case-design", json=data)
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    matching = [entry for entry in detail if tuple(entry["loc"][-2:]) == ("inner", "sizing")]
    assert matching, detail
    assert matching[0]["msg"] == (
        "Value error, This would check up to 49,284 inner and case combinations, "
        "over the limit of 30,000; narrow the ranges."
    )
    assert matching[0]["loc"] == ["body", 3, "inner", "sizing"]


# --- degraded pool (Phase 2 behaviour, preserved for both v2 and v3) -------


def _fake_executor():
    class _FakeExecutor:
        def __init__(self):
            self.shutdown_calls = []

        def shutdown(self, *, wait, cancel_futures):
            self.shutdown_calls.append((wait, cancel_futures))

    return _FakeExecutor()


def test_v2_degraded_pool_replaced(client, monkeypatch):
    old_executor = _fake_executor()
    new_executor = _fake_executor()
    client.app.state.case_executor = old_executor
    monkeypatch.setattr(api_main, "_build_case_executor", lambda: new_executor)

    def _degraded(inputs, *, executor=None):
        return CaseDesignResult(
            schema_version=2,
            solver_version="test",
            candidates=[],
            excluded=[],
            meta=CaseDesignMeta(
                search_complete=True,
                raw_candidates=0,
                distinct_candidates=0,
                duplicates=0,
                solved=0,
                excluded_total=0,
                not_solved=0,
                pool_degraded=True,
            ),
        )

    monkeypatch.setattr(routes_casedesign, "design_cases", _degraded)
    resp = client.post("/api/case-design", json=_v2_request())
    assert resp.status_code == 200
    assert resp.json()["meta"]["pool_degraded"] is True
    assert old_executor.shutdown_calls == [(False, True)]
    assert client.app.state.case_executor is new_executor


def test_v3_degraded_pool_replaced(client, monkeypatch):
    old_executor = _fake_executor()
    new_executor = _fake_executor()
    client.app.state.case_executor = old_executor
    monkeypatch.setattr(api_main, "_build_case_executor", lambda: new_executor)

    def _degraded(inputs, *, executor=None):
        return CaseDesignResultV3(
            schema_version=3,
            solver_version="test",
            candidates=[],
            excluded=[],
            meta=CaseDesignMetaV3(
                search_complete=True,
                raw_candidates=0,
                distinct_candidates=0,
                duplicates=0,
                solved=0,
                excluded_total=0,
                not_solved=0,
                pool_degraded=True,
            ),
        )

    monkeypatch.setattr(routes_casedesign, "design_cases_v3", _degraded)
    resp = client.post("/api/case-design", json=_v3_request_with_inner())
    assert resp.status_code == 200
    assert resp.json()["meta"]["pool_degraded"] is True
    assert old_executor.shutdown_calls == [(False, True)]
    assert client.app.state.case_executor is new_executor
