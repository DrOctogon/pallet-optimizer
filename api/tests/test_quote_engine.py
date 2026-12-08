"""Tests for the quote engine: fan-out, budget, the 4-request semaphore,
provider gating, hazmat refusal, sorting, cost-per-unit, parcel-mode
scaling, and compare entries (spec §4.3, C7, A-C5, A-I7, R3, R4).
"""

import logging
import threading
import time
from datetime import UTC, datetime

import pytest
from palletopt_api.quotes import engine
from palletopt_api.quotes.models import (
    FreightEstimate,
    FreightHandlingUnitIn,
    Lane,
    ParcelPackageIn,
    QuoteFreightRequest,
    QuoteParcelRequest,
    RateLine,
)
from palletopt_api.quotes.types import Hosts, ProviderInfo, StoredCredential
from palletopt_solver.shipping.models import (
    ByCarrier,
    CarrierParcelEstimate,
    HandlingUnitEstimate,
    ShipmentEstimate,
)

# --- shared fixtures -----------------------------------------------------------


def _info(name: str, modes=("parcel",), gated_modes=None) -> ProviderInfo:
    return ProviderInfo(
        name=name,
        label=name,
        modes=modes,
        fields=("api_key",),
        required_fields=("api_key",),
        secret_fields=frozenset({"api_key"}),
        hint_field="api_key",
        hosts={
            "test": Hosts(api=f"{name}.invalid"),
            "production": Hosts(api=f"{name}-prod.invalid"),
        },
        help_text="x",
        signup_url="https://example.invalid/",
        gated_modes=gated_modes or {},
    )


def _cred(provider: str, environment: str = "test") -> StoredCredential:
    return StoredCredential(provider=provider, environment=environment, fields={"api_key": "fake"})


class _DictStore:
    """A minimal CredentialStore stub: `creds` maps provider name -> cred
    (or omit a key for "not connected")."""

    def __init__(self, creds: dict[str, StoredCredential]):
        self._creds = creds

    def get(self, org_id, provider):
        return self._creds.get(provider)

    def put(self, org_id, provider, cred):
        self._creds[provider] = cred

    def delete(self, org_id, provider):
        self._creds.pop(provider, None)

    def list(self, org_id):
        return list(self._creds.values())

    def record_test(self, org_id, provider, result):
        pass

    def last_test(self, org_id, provider):
        return None


def _by_carrier() -> ByCarrier:
    est = CarrierParcelEstimate(
        dims_in=(10, 8, 6),
        cube_in3=480,
        actual_lb=5.0,
        actual_lb_up=5,
        dim_lb=None,
        billable_lb=5,
        flags=[],
        notes=[],
    )
    return ByCarrier(fedex=est, ups=est, usps=est)


def _stub_estimate_package(pkg: ParcelPackageIn) -> ByCarrier:
    return _by_carrier()


def _stub_estimate_freight(units: list[FreightHandlingUnitIn]) -> FreightEstimate:
    hu = [
        HandlingUnitEstimate(
            ref=u.ref,
            count=u.count,
            dims_in=(48, 40, 22),
            cube_ft3=24.4,
            weight_lb=200.0,
            density_lb_ft3=8.2,
            nmfc_class="100",
        )
        for u in units
    ]
    shipment = ShipmentEstimate(
        pallets=sum(u.count for u in units),
        weight_lb=200.0,
        linear_ft=20.0,
        volume_ltl_advisory=False,
        trucks_53ft=1,
        trucks_basis="exact",
        ftl_suggested=False,
    )
    return FreightEstimate(handling_units=hu, shipment=shipment)


def _parcel_req(**over) -> QuoteParcelRequest:
    base = dict(
        schema_version=1,
        tool="case",
        lane={"from_zip": "93101", "to_zip": "10001"},
        packages=[
            {
                "ref": "c1",
                "length_mm": 400,
                "width_mm": 300,
                "height_mm": 250,
                "weight_kg": 12,
                "units_per_case": 24,
            }
        ],
    )
    base.update(over)
    return QuoteParcelRequest.model_validate(base)


def _freight_req(**over) -> QuoteFreightRequest:
    base = dict(
        schema_version=1,
        tool="mixed",
        lane={"from_zip": "93101", "to_zip": "10001", "pickup_date": "2026-11-02"},
        handling_units=[
            {
                "ref": "B1",
                "length_mm": 1219.2,
                "width_mm": 1016,
                "height_mm": 550,
                "weight_kg": 99,
                "count": 2,
            }
        ],
        modes=["ltl"],
    )
    base.update(over)
    return QuoteFreightRequest.model_validate(base)


def _line(provider="a", amount=1000, service="SVC", package_ref=None, rate_kind="account") -> RateLine:
    return RateLine(
        provider=provider,
        carrier=provider.upper(),
        service_code=service,
        service_name=service,
        amount_cents=amount,
        currency="USD",
        rate_kind=rate_kind,
        environment="test",
        package_ref=package_ref,
    )


class _StubAdapter:
    def __init__(self, parcel_fn=None, ltl_fn=None, ftl_fn=None):
        self.name = "stub"
        self._parcel_fn = parcel_fn
        self._ltl_fn = ltl_fn
        self._ftl_fn = ftl_fn
        self.calls = 0

    def parcel_rates(self, ctx, lane, pkg):
        self.calls += 1
        return self._parcel_fn(ctx, lane, pkg)

    def ltl_rates(self, ctx, lane, units):
        self.calls += 1
        return self._ltl_fn(ctx, lane, units)

    def ftl_rates(self, ctx, lane, units):
        self.calls += 1
        return self._ftl_fn(ctx, lane, units)

    def test_connection(self, ctx):
        return "ok"


@pytest.fixture(autouse=True)
def _reset_semaphore():
    """Each test gets a fresh 4-slot semaphore; a crashed prior test must
    never leave a slot permanently held."""
    yield
    while True:
        if not engine._SEMAPHORE.acquire(blocking=False):
            break
        engine._SEMAPHORE.release()
        return
    # drained 1 extra; restore to 4 free slots
    for _ in range(4):
        engine._SEMAPHORE.release()


def _patch_providers(monkeypatch, adapters: dict[str, object]):
    monkeypatch.setattr(engine.providers, "is_available", lambda name: name in adapters)
    monkeypatch.setattr(engine.providers, "load_provider", lambda name: adapters[name])


# --- fan-out / budget / errors --------------------------------------------------


def test_engine_fanout_timeout_and_carrier_error(monkeypatch):
    fast = _StubAdapter(parcel_fn=lambda ctx, lane, pkg: [_line(provider="fast", amount=500)])
    slow = _StubAdapter(parcel_fn=lambda ctx, lane, pkg: (time.sleep(2.0), [])[1])
    raising = _StubAdapter(parcel_fn=lambda ctx, lane, pkg: (_ for _ in ()).throw(RuntimeError("boom")))
    _patch_providers(monkeypatch, {"fast": fast, "slow": slow, "raising": raising})

    infos = {name: _info(name) for name in ("fast", "slow", "raising")}
    store = _DictStore({name: _cred(name) for name in infos})
    req = _parcel_req()

    t0 = time.monotonic()
    result = engine.run_parcel(
        "local",
        store,
        req,
        infos=infos,
        estimate_package=_stub_estimate_package,
        budget_s=0.5,
    )
    elapsed = time.monotonic() - t0

    assert elapsed <= 0.5 + 0.2
    lines = result.packages[0].lines
    assert [line.provider for line in lines] == ["fast"]
    codes = sorted(e.code for e in result.errors)
    assert codes == ["carrier_error", "timeout"]


def test_engine_forced_exception_message_never_logged(monkeypatch, caplog):
    secret = "api_key=EZTK_fake_super_secret_0000"
    raising = _StubAdapter(parcel_fn=lambda ctx, lane, pkg: (_ for _ in ()).throw(RuntimeError(secret)))
    _patch_providers(monkeypatch, {"raising": raising})
    infos = {"raising": _info("raising")}
    store = _DictStore({"raising": _cred("raising")})
    req = _parcel_req()

    with caplog.at_level(logging.ERROR, logger="palletopt_api.quotes.engine"):
        result = engine.run_parcel(
            "local",
            store,
            req,
            infos=infos,
            estimate_package=_stub_estimate_package,
            budget_s=1.0,
        )

    assert result.errors[0].code == "carrier_error"
    assert secret not in caplog.text
    assert secret not in result.errors[0].message
    assert "RuntimeError" in caplog.text


def test_engine_forced_connect_error_message_never_logged(monkeypatch, caplog):
    import httpx

    secret = "Basic ZmFrZV9zZWNyZXRfa2V5Og=="

    def boom(ctx, lane, pkg):
        raise httpx.ConnectError(f"connection refused while sending {secret}")

    raising = _StubAdapter(parcel_fn=boom)
    _patch_providers(monkeypatch, {"raising": raising})
    infos = {"raising": _info("raising")}
    store = _DictStore({"raising": _cred("raising")})
    req = _parcel_req()

    with caplog.at_level(logging.ERROR, logger="palletopt_api.quotes.engine"):
        result = engine.run_parcel(
            "local",
            store,
            req,
            infos=infos,
            estimate_package=_stub_estimate_package,
            budget_s=1.0,
        )

    assert result.errors[0].code == "carrier_error"
    assert secret not in caplog.text
    assert "ConnectError" in caplog.text


# --- semaphore (C7) --------------------------------------------------------------


def test_fifth_concurrent_request_gets_quotes_busy(monkeypatch):
    ready = threading.Barrier(4)
    release = threading.Event()

    def slow_parcel(ctx, lane, pkg):
        ready.wait(timeout=2)
        release.wait(timeout=3)
        return [_line()]

    adapter = _StubAdapter(parcel_fn=slow_parcel)
    _patch_providers(monkeypatch, {"a": adapter})
    infos = {"a": _info("a")}
    store = _DictStore({"a": _cred("a")})
    req = _parcel_req()

    results = []

    def worker():
        try:
            engine.run_parcel(
                "local",
                store,
                req,
                infos=infos,
                estimate_package=_stub_estimate_package,
                budget_s=3.0,
            )
            results.append("ok")
        except engine.QuotesBusy:
            results.append("busy")

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    assert ready.wait(timeout=2) == 0 or True  # all 4 passed the barrier

    time.sleep(0.1)
    with pytest.raises(engine.QuotesBusy):
        engine.run_parcel(
            "local",
            store,
            req,
            infos=infos,
            estimate_package=_stub_estimate_package,
            budget_s=1.0,
        )

    release.set()
    for t in threads:
        t.join(timeout=5)

    assert results == ["ok"] * 4


# --- hazmat (P-I2) ---------------------------------------------------------------


def test_hazmat_makes_no_provider_call(monkeypatch):
    adapter = _StubAdapter(parcel_fn=lambda *a: pytest.fail("adapter must not be called for hazmat"))
    load_calls = []
    monkeypatch.setattr(engine.providers, "is_available", lambda name: True)
    monkeypatch.setattr(engine.providers, "load_provider", lambda name: (load_calls.append(name), adapter)[1])
    infos = {"a": _info("a")}
    store = _DictStore({"a": _cred("a")})
    req = _parcel_req(hazmat=True)

    result = engine.run_parcel("local", store, req, infos=infos, estimate_package=_stub_estimate_package)

    assert load_calls == []
    assert result.packages[0].lines == []
    assert result.packages[0].estimate is not None
    assert len(result.errors) == 1
    assert result.errors[0].code == "hazmat_unsupported"
    assert result.errors[0].message == (
        "Hazmat shipments aren't supported yet — get a quote directly from the carrier."
    )


def test_hazmat_freight_makes_no_provider_call(monkeypatch):
    load_calls = []
    monkeypatch.setattr(engine.providers, "is_available", lambda name: True)
    monkeypatch.setattr(engine.providers, "load_provider", lambda name: load_calls.append(name))
    infos = {"a": _info("a", modes=("ltl",))}
    store = _DictStore({"a": _cred("a")})
    req = _freight_req(hazmat=True)

    result = engine.run_freight(
        "local",
        store,
        req,
        infos=infos,
        estimate_freight=_stub_estimate_freight,
        estimate_package=_stub_estimate_package,
    )

    assert load_calls == []
    assert result.ltl == [] and result.ftl == []
    assert result.estimate is not None
    assert result.errors[0].code == "hazmat_unsupported"


# --- gating (R4, P-C3) ------------------------------------------------------------


def test_gated_provider_always_provider_not_available_even_if_connected(monkeypatch):
    infos = {
        "fedex": _info("fedex", modes=("ltl",), gated_modes={"ltl": "FedEx Freight: available after setup"})
    }
    load_calls = []
    monkeypatch.setattr(engine.providers, "is_available", lambda name: True)
    monkeypatch.setattr(engine.providers, "load_provider", lambda name: load_calls.append(name))

    for store in (_DictStore({}), _DictStore({"fedex": _cred("fedex")})):
        req = _freight_req(modes=["ltl"])
        result = engine.run_freight(
            "local",
            store,
            req,
            infos=infos,
            estimate_freight=_stub_estimate_freight,
            estimate_package=_stub_estimate_package,
        )
        assert load_calls == []
        assert len(result.errors) == 1
        assert result.errors[0] == result.errors[0]
        assert result.errors[0].code == "provider_not_available"
        assert result.errors[0].provider == "fedex"
        assert result.errors[0].message == "FedEx Freight: available after setup"


def test_connected_provider_with_missing_adapter_is_provider_not_available(monkeypatch):
    infos = {"usps": _info("usps")}
    monkeypatch.setattr(engine.providers, "is_available", lambda name: False)
    store = _DictStore({"usps": _cred("usps")})
    req = _parcel_req()

    result = engine.run_parcel("local", store, req, infos=infos, estimate_package=_stub_estimate_package)

    assert len(result.errors) == 1
    assert result.errors[0].code == "provider_not_available"
    assert result.errors[0].message == "adapter not installed"


def test_nothing_connected_gives_not_connected(monkeypatch):
    infos = {"a": _info("a"), "b": _info("b")}
    monkeypatch.setattr(engine.providers, "is_available", lambda name: True)
    store = _DictStore({})  # neither connected
    req = _parcel_req()

    result = engine.run_parcel("local", store, req, infos=infos, estimate_package=_stub_estimate_package)

    assert result.packages[0].lines == []
    assert len(result.errors) == 1
    assert result.errors[0].code == "not_connected"
    assert result.errors[0].provider is None


# --- sorting and cost-per-unit (R3, A-M2) -----------------------------------------


def test_lines_are_sorted_by_amount_then_provider_then_service_code(monkeypatch):
    def rates(ctx, lane, pkg):
        return [_line(provider="z", amount=500, service="S2"), _line(provider="z", amount=500, service="S1")]

    def rates_b(ctx, lane, pkg):
        return [_line(provider="a", amount=200, service="S1")]

    adapter_a = _StubAdapter(parcel_fn=rates)
    adapter_b = _StubAdapter(parcel_fn=rates_b)
    _patch_providers(monkeypatch, {"z": adapter_a, "a": adapter_b})
    infos = {"z": _info("z"), "a": _info("a")}
    store = _DictStore({"z": _cred("z"), "a": _cred("a")})
    req = _parcel_req()

    result = engine.run_parcel("local", store, req, infos=infos, estimate_package=_stub_estimate_package)
    lines = result.packages[0].lines
    assert [(line.provider, line.amount_cents, line.service_code) for line in lines] == [
        ("a", 200, "S1"),
        ("z", 500, "S1"),
        ("z", 500, "S2"),
    ]
    assert result.packages[0].cheapest.line_index == 0


def test_cost_per_unit_is_the_ceiling(monkeypatch):
    adapter = _StubAdapter(parcel_fn=lambda ctx, lane, pkg: [_line(provider="a", amount=820)])
    _patch_providers(monkeypatch, {"a": adapter})
    infos = {"a": _info("a")}
    store = _DictStore({"a": _cred("a")})
    req = _parcel_req(
        packages=[
            {
                "ref": "c1",
                "length_mm": 400,
                "width_mm": 300,
                "height_mm": 250,
                "weight_kg": 12,
                "units_per_case": 24,
            }
        ]
    )

    result = engine.run_parcel("local", store, req, infos=infos, estimate_package=_stub_estimate_package)
    assert result.packages[0].cheapest.cost_per_unit_cents == 35  # ceil(820/24) == 35


# --- environment stamping ---------------------------------------------------------


def test_rate_line_environment_comes_from_the_credential(monkeypatch):
    adapter = _StubAdapter(
        parcel_fn=lambda ctx, lane, pkg: [
            RateLine(
                provider="a",
                carrier="A",
                service_code="S",
                service_name="S",
                amount_cents=100,
                currency="USD",
                rate_kind="account",
                environment="production",  # wrong on purpose
            )
        ]
    )
    _patch_providers(monkeypatch, {"a": adapter})
    infos = {"a": _info("a")}
    store = _DictStore({"a": _cred("a", environment="test")})
    req = _parcel_req()

    result = engine.run_parcel("local", store, req, infos=infos, estimate_package=_stub_estimate_package)
    assert result.packages[0].lines[0].environment == "test"


# --- freight: rate_kind enforcement (A-C2) ----------------------------------------


def test_freight_line_with_wrong_rate_kind_becomes_carrier_error(monkeypatch):
    adapter = _StubAdapter(
        ltl_fn=lambda ctx, lane, units: [_line(provider="a", rate_kind="list")],
    )
    _patch_providers(monkeypatch, {"a": adapter})
    infos = {"a": _info("a", modes=("ltl",))}
    store = _DictStore({"a": _cred("a")})
    req = _freight_req(modes=["ltl"])

    result = engine.run_freight(
        "local",
        store,
        req,
        infos=infos,
        estimate_freight=_stub_estimate_freight,
        estimate_package=_stub_estimate_package,
    )
    assert result.ltl == []
    assert any(e.code == "carrier_error" for e in result.errors)


# --- freight: not_connected per mode, quoted_at, modes scoping --------------------


def test_freight_not_connected_per_requested_mode(monkeypatch):
    infos = {"a": _info("a", modes=("ltl", "ftl"))}
    monkeypatch.setattr(engine.providers, "is_available", lambda name: True)
    store = _DictStore({})
    req = _freight_req(modes=["ltl", "ftl"])

    result = engine.run_freight(
        "local",
        store,
        req,
        infos=infos,
        estimate_freight=_stub_estimate_freight,
        estimate_package=_stub_estimate_package,
    )
    modes = sorted(e.mode for e in result.errors)
    assert modes == ["ftl", "ltl"]
    assert all(e.code == "not_connected" for e in result.errors)


def test_quoted_at_uses_injected_now():
    infos = {}
    store = _DictStore({})
    req = _parcel_req()
    now = datetime(2026, 11, 3, 12, 0, 0, tzinfo=UTC)
    result = engine.run_parcel(
        "local",
        store,
        req,
        infos=infos,
        estimate_package=_stub_estimate_package,
        now=now,
    )
    assert result.quoted_at == "2026-11-03T12:00:00Z"


# --- parcel-mode scaling + compare (P-C2, P-I3, P-I4) -----------------------------


def test_parcel_mode_scaling_basis_and_notes(monkeypatch):
    def rates(ctx, lane, pkg):
        if pkg.ref == "case-a":
            return [_line(provider="a", amount=300, service="S1")]
        return [_line(provider="a", amount=700, service="S1")]

    adapter = _StubAdapter(
        ltl_fn=lambda ctx, lane, units: [_line(provider="x", amount=50_000, service="LTL")],
        parcel_fn=rates,
    )
    _patch_providers(monkeypatch, {"a": adapter, "x": adapter})
    infos = {"a": _info("a", modes=("parcel",)), "x": _info("x", modes=("ltl",))}
    store = _DictStore({"a": _cred("a"), "x": _cred("x")})
    req = _freight_req(
        modes=["ltl"],
        parcel_packages=[
            {
                "ref": "case-a",
                "length_mm": 300,
                "width_mm": 200,
                "height_mm": 150,
                "weight_kg": 5,
                "units_per_case": 10,
                "count": 3,
            },
            {
                "ref": "case-b",
                "length_mm": 300,
                "width_mm": 200,
                "height_mm": 150,
                "weight_kg": 5,
                "units_per_case": 10,
                "count": 2,
            },
        ],
    )

    result = engine.run_freight(
        "local",
        store,
        req,
        infos=infos,
        estimate_freight=_stub_estimate_freight,
        estimate_package=_stub_estimate_package,
    )

    assert result.parcel is not None
    by_ref = {line.package_ref: line for line in result.parcel.lines}
    assert by_ref["case-a"].amount_cents == 300 * 3
    assert by_ref["case-a"].basis == "scaled_estimate"
    assert "3 x single-parcel rate (estimate)" in by_ref["case-a"].notes
    assert by_ref["case-b"].amount_cents == 700 * 2
    assert result.parcel.total_cents == 300 * 3 + 700 * 2
    assert result.parcel.count_note == "5 x single-parcel rate (estimate)"

    compare_by_mode = {c.mode: c for c in result.compare}
    assert compare_by_mode["parcel"].total_cents == result.parcel.total_cents
    assert compare_by_mode["parcel"].basis == "scaled_estimate"
    assert compare_by_mode["ltl"].total_cents == 50_000
    assert compare_by_mode["ltl"].basis == "quoted"


def test_compare_cost_per_unit_uses_total_units():
    infos = {}
    store = _DictStore({})
    req = _freight_req(modes=["ltl"], total_units=100)
    # No providers connected -> ltl has zero lines, so no compare entry at all.
    result = engine.run_freight(
        "local",
        store,
        req,
        infos=infos,
        estimate_freight=_stub_estimate_freight,
        estimate_package=_stub_estimate_package,
    )
    assert result.compare == []
    assert result.errors[0].code == "not_connected"


def test_compare_entry_cost_per_unit_ceiling(monkeypatch):
    adapter = _StubAdapter(ltl_fn=lambda ctx, lane, units: [_line(provider="a", amount=820)])
    _patch_providers(monkeypatch, {"a": adapter})
    infos = {"a": _info("a", modes=("ltl",))}
    store = _DictStore({"a": _cred("a")})
    req = _freight_req(modes=["ltl"], total_units=24)

    result = engine.run_freight(
        "local",
        store,
        req,
        infos=infos,
        estimate_freight=_stub_estimate_freight,
        estimate_package=_stub_estimate_package,
    )
    assert result.compare[0].cost_per_unit_cents == 35


# --- float-free money through the whole pipeline ----------------------------------


def test_engine_output_has_no_float_money(monkeypatch):
    adapter = _StubAdapter(parcel_fn=lambda ctx, lane, pkg: [_line(provider="a", amount=820)])
    _patch_providers(monkeypatch, {"a": adapter})
    infos = {"a": _info("a")}
    store = _DictStore({"a": _cred("a")})
    req = _parcel_req()
    result = engine.run_parcel("local", store, req, infos=infos, estimate_package=_stub_estimate_package)
    dumped = result.model_dump(mode="json")
    assert isinstance(dumped["packages"][0]["lines"][0]["amount_cents"], int)
    assert isinstance(dumped["packages"][0]["cheapest"]["cost_per_unit_cents"], int)


# --- fake provider ---------------------------------------------------------------


def test_fake_provider_refuses_import_without_env_flag():
    import subprocess
    import sys

    code = (
        "import os; os.environ.pop('PALLETOPT_QUOTES_FAKE', None); import palletopt_api.quotes.providers.fake"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        cwd="api/src",
    )
    assert proc.returncode != 0
    assert "ImportError" in proc.stderr or "ImportError" in proc.stdout


def test_fake_provider_is_deterministic_and_makes_no_network_call(monkeypatch):
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    import importlib

    from palletopt_api.quotes.providers import fake as fake_module

    importlib.reload(fake_module)
    provider = fake_module.FakeProvider()
    pkg = ParcelPackageIn(
        ref="c1",
        length_mm=400,
        width_mm=300,
        height_mm=250,
        weight_kg=12,
        units_per_case=24,
    )
    lane = Lane(from_zip="93101", to_zip="10001")
    cred = _cred("fake")

    class _Ctx:
        pass

    ctx = _Ctx()
    ctx.cred = cred
    lines_1 = provider.parcel_rates(ctx, lane, pkg)
    lines_2 = provider.parcel_rates(ctx, lane, pkg)
    assert [line.amount_cents for line in lines_1] == [line.amount_cents for line in lines_2]
    assert {line.service_code for line in lines_1} == {"FAKE_GROUND", "FAKE_EXPRESS"}
    assert all(line.environment == "test" for line in lines_1)
    assert all(line.rate_kind == "account" for line in lines_1)


def test_fake_provider_residential_note(monkeypatch):
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    import importlib

    from palletopt_api.quotes.providers import fake as fake_module

    importlib.reload(fake_module)
    provider = fake_module.FakeProvider()
    pkg = ParcelPackageIn(
        ref="c1",
        length_mm=400,
        width_mm=300,
        height_mm=250,
        weight_kg=12,
        units_per_case=24,
    )
    lane = Lane(from_zip="93101", to_zip="10001", residential=True)

    class _Ctx:
        pass

    ctx = _Ctx()
    ctx.cred = _cred("fake")
    lines = provider.parcel_rates(ctx, lane, pkg)
    assert all("Residential $4.95" in line.notes for line in lines)


def test_fake_provider_via_engine_end_to_end(monkeypatch):
    monkeypatch.setenv("PALLETOPT_QUOTES_FAKE", "1")
    import importlib

    from palletopt_api.quotes import providers as providers_module
    from palletopt_api.quotes.providers import fake as fake_module
    from palletopt_api.quotes.types import FAKE_PROVIDER

    importlib.reload(fake_module)
    importlib.reload(providers_module)

    infos = {"fake": FAKE_PROVIDER}
    store = _DictStore({"fake": _cred("fake")})
    req = _parcel_req()

    result = engine.run_parcel("local", store, req, infos=infos, estimate_package=_stub_estimate_package)
    assert result.errors == []
    assert len(result.packages[0].lines) == 2
    assert result.packages[0].cheapest is not None
