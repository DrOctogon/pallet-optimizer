"""The quote engine: per-request fan-out, the 4-request semaphore, provider
selection/gating, hazmat refusal, and compare/basis rules (spec §4.3, C7).

`run_parcel` and `run_freight` are the only two entry points. Both:

- acquire the module-wide `BoundedSemaphore(4)` non-blocking, raising
  `QuotesBusy` for a 5th concurrent request (C7; Task 7 maps this to a 429);
- always compute the geometry estimate (via the injected `estimate_package`/
  `estimate_freight`), even when nothing can be quoted;
- refuse hazmat shipments outright: no provider call at all, one
  `hazmat_unsupported` error (P-I2);
- select providers per mode from `infos`, applying §3.1a's gates (R4): a
  gated provider+mode always yields `provider_not_available` with the gate
  reason, whether connected or not; a connected provider whose adapter
  module isn't installed also yields `provider_not_available`; an
  unconnected, non-gated provider is skipped silently; if a mode ends with
  zero lines and zero errors, one `not_connected` error is added;
- build their OWN `ThreadPoolExecutor`, sized to the call count, submit
  every call at once, wait up to `budget_s`, mark anything still running as
  `timeout`, and `shutdown(wait=False, cancel_futures=True)` so an abandoned
  thread never blocks the response (C7, A-C5);
- wrap any non-`ProviderError` exception from an adapter as `carrier_error`,
  logged via `http.safe_log_exception` (never the exception's own message —
  A-I7);
- sort lines by `(amount_cents, provider, service_code)` and errors by
  `(provider or "", mode or "", package_ref or "", code)` (R3);
- stamp every returned `RateLine.environment` from the credential that made
  the call, not whatever the adapter happened to set.

Adapters (`estimate_package`/`estimate_freight`, the real solver functions
in Task 7) are injected, never imported here, so this module has no
dependency on `parcel.py`/`freight.py`.
"""

from __future__ import annotations

import contextlib
import functools
import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
from palletopt_solver.shipping.models import ByCarrier

from . import http as quote_http
from . import providers
from .errors import ProviderError
from .models import (
    Cheapest,
    CompareEntry,
    FreightEstimate,
    FreightHandlingUnitIn,
    FreightLane,
    Lane,
    ParcelModeResult,
    ParcelPackageIn,
    ParcelPackageResult,
    ProviderErrorOut,
    QuoteFreightRequest,
    QuoteFreightResult,
    QuoteMeta,
    QuoteParcelRequest,
    QuoteParcelResult,
    RateLine,
)
from .providers.base import CallContext
from .types import CredentialStore, ProviderInfo, StoredCredential

_LOGGER = logging.getLogger("palletopt_api.quotes.engine")

_HAZMAT_MESSAGE = "Hazmat shipments aren't supported yet — get a quote directly from the carrier."

# Process-wide: OAuth tokens are cached per (org, provider, environment)
# across requests, not per request (§3.4).
_TOKENS = quote_http.TokenCache()

# C7: at most 4 concurrent quote requests, process-wide.
_SEMAPHORE = threading.BoundedSemaphore(4)


class QuotesBusy(Exception):
    """Raised when all 4 concurrent quote-request slots are in use (C7)."""


@contextlib.contextmanager
def _quota_slot():
    if not _SEMAPHORE.acquire(blocking=False):
        raise QuotesBusy("all quote-request slots are busy")
    try:
        yield
    finally:
        _SEMAPHORE.release()


def _ceil_div(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


def _iso_now(now: datetime | None) -> str:
    moment = now if now is not None else datetime.now(UTC)
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class _Job:
    provider: str
    kind: str  # "parcel" | "ltl" | "ftl" | "parcel_mode"
    package_ref: str | None
    environment: str
    fn: Callable[[], list[RateLine]]


class _FanOutTimeout(Exception):
    """Internal sentinel for a job still running when the budget expires."""


def _run_job(fn: Callable[[], Any]) -> tuple[Any, BaseException | None, float]:
    start = time.perf_counter()
    try:
        return fn(), None, (time.perf_counter() - start) * 1000
    except BaseException as exc:  # noqa: BLE001 - classified by the caller, never re-raised bare
        return None, exc, (time.perf_counter() - start) * 1000


def _fan_out(jobs: list[_Job], budget_s: float) -> list[tuple[_Job, Any, BaseException | None, float]]:
    """Runs every job in its own thread in a pool sized to `len(jobs)`,
    waits at most `budget_s` from submission, and marks anything still
    running as a timeout. Never blocks past the budget (C7, A-C5)."""
    if not jobs:
        return []
    executor = ThreadPoolExecutor(max_workers=len(jobs))
    try:
        future_to_job = {executor.submit(_run_job, job.fn): job for job in jobs}
        done, not_done = wait(future_to_job.keys(), timeout=budget_s)
        results: list[tuple[_Job, Any, BaseException | None, float]] = []
        for future in done:
            job = future_to_job[future]
            value, exc, ms = future.result()
            results.append((job, value, exc, ms))
        for future in not_done:
            job = future_to_job[future]
            results.append((job, None, _FanOutTimeout(), budget_s * 1000))
        return results
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def _classify_exception(exc: BaseException) -> tuple[str, str]:
    if isinstance(exc, _FanOutTimeout):
        return "timeout", "carrier call timed out"
    if isinstance(exc, ProviderError):
        return exc.code, exc.message
    return "carrier_error", "the carrier adapter raised an unexpected error"


def _select_providers(
    infos: dict[str, ProviderInfo],
    store: CredentialStore,
    org_id: str,
    mode: str,
    requested: list[str] | None,
) -> tuple[list[tuple[ProviderInfo, StoredCredential]], list[ProviderErrorOut]]:
    """Providers that support `mode`, narrowed by `requested` (R4):
    - a gated provider+mode -> `provider_not_available` with the gate reason,
      whether connected or not;
    - a connected provider whose adapter module isn't installed ->
      `provider_not_available` "adapter not installed";
    - an unconnected, non-gated provider is skipped silently.
    """
    errors: list[ProviderErrorOut] = []
    selected: list[tuple[ProviderInfo, StoredCredential]] = []
    names = [name for name, info in infos.items() if mode in info.modes]
    if requested is not None:
        names = [n for n in names if n in requested]
    for name in names:
        info = infos[name]
        gate_reason = info.gated_modes.get(mode)
        if gate_reason:
            errors.append(
                ProviderErrorOut(provider=name, code="provider_not_available", message=gate_reason, mode=mode)
            )
            continue
        cred = store.get(org_id, name)
        if cred is None:
            continue
        if not providers.is_available(name):
            errors.append(
                ProviderErrorOut(
                    provider=name,
                    code="provider_not_available",
                    message="adapter not installed",
                    mode=mode,
                )
            )
            continue
        selected.append((info, cred))
    return selected, errors


def _build_ctx(
    info: ProviderInfo,
    cred: StoredCredential,
    transports: dict[str, httpx.BaseTransport] | None,
    org_id: str,
) -> CallContext:
    transport = (transports or {}).get(info.name)
    client = quote_http.make_client(info, cred.environment, transport=transport)
    return CallContext(client=client, cred=cred, org_id=org_id, tokens=_TOKENS)


def _call_parcel(
    info: ProviderInfo,
    cred: StoredCredential,
    transports: dict[str, httpx.BaseTransport] | None,
    org_id: str,
    lane: Lane,
    pkg: ParcelPackageIn,
) -> list[RateLine]:
    ctx = _build_ctx(info, cred, transports, org_id)
    adapter = providers.load_provider(info.name)
    with ctx.client:
        return adapter.parcel_rates(ctx, lane, pkg)


def _assert_account_rate_kind(lines: list[RateLine]) -> None:
    """Freight lines (LTL/FTL) must be `rate_kind: "account"` (A-C2)."""
    for line in lines:
        if line.rate_kind != "account":
            raise ValueError(f"freight RateLine.rate_kind must be 'account', got {line.rate_kind!r}")


def _call_ltl(
    info: ProviderInfo,
    cred: StoredCredential,
    transports: dict[str, httpx.BaseTransport] | None,
    org_id: str,
    lane: FreightLane,
    units: list[FreightHandlingUnitIn],
) -> list[RateLine]:
    ctx = _build_ctx(info, cred, transports, org_id)
    adapter = providers.load_provider(info.name)
    with ctx.client:
        lines = adapter.ltl_rates(ctx, lane, units)
    _assert_account_rate_kind(lines)
    return lines


def _call_ftl(
    info: ProviderInfo,
    cred: StoredCredential,
    transports: dict[str, httpx.BaseTransport] | None,
    org_id: str,
    lane: FreightLane,
    units: list[FreightHandlingUnitIn],
) -> list[RateLine]:
    ctx = _build_ctx(info, cred, transports, org_id)
    adapter = providers.load_provider(info.name)
    with ctx.client:
        lines = adapter.ftl_rates(ctx, lane, units)
    _assert_account_rate_kind(lines)
    return lines


def _freight_lane_to_parcel_lane(lane: FreightLane) -> Lane:
    return Lane(from_zip=lane.from_zip, to_zip=lane.to_zip, residential=False, ship_date=lane.pickup_date)


def _mode_compare(mode: str, lines: list[RateLine], total_units: int | None) -> CompareEntry | None:
    """One `CompareEntry` for `mode` when it has >= 1 line (§4.3). For
    `ltl`/`ftl`, `total_cents` is the cheapest single line (each line
    already quotes the whole shipment). For `parcel`, it's the sum of the
    (already-scaled) per-package lines, with `basis: "scaled_estimate"`."""
    if not lines:
        return None
    cheapest = min(lines, key=lambda line: (line.amount_cents, line.provider, line.service_code))
    if mode == "parcel":
        total_cents = sum(line.amount_cents for line in lines)
        basis = "scaled_estimate"
    else:
        total_cents = cheapest.amount_cents
        basis = "quoted"
    cost_per_unit_cents = _ceil_div(total_cents, total_units) if total_units else None
    return CompareEntry(
        mode=mode,
        total_cents=total_cents,
        cost_per_unit_cents=cost_per_unit_cents,
        provider=cheapest.provider,
        service_name=cheapest.service_name,
        basis=basis,
    )


def _sort_lines(lines: list[RateLine]) -> list[RateLine]:
    return sorted(lines, key=lambda line: (line.amount_cents, line.provider, line.service_code))


def _sort_errors(errors: list[ProviderErrorOut]) -> list[ProviderErrorOut]:
    return sorted(
        errors, key=lambda err: (err.provider or "", err.mode or "", err.package_ref or "", err.code)
    )


def run_parcel(
    org_id: str,
    store: CredentialStore,
    req: QuoteParcelRequest,
    *,
    infos: dict[str, ProviderInfo],
    estimate_package: Callable[[ParcelPackageIn], ByCarrier],
    budget_s: float = 15.0,
    transports: dict[str, httpx.BaseTransport] | None = None,
    now: datetime | None = None,
) -> QuoteParcelResult:
    with _quota_slot():
        return _run_parcel(org_id, store, req, infos, estimate_package, budget_s, transports, now)


def _run_parcel(
    org_id: str,
    store: CredentialStore,
    req: QuoteParcelRequest,
    infos: dict[str, ProviderInfo],
    estimate_package: Callable[[ParcelPackageIn], ByCarrier],
    budget_s: float,
    transports: dict[str, httpx.BaseTransport] | None,
    now: datetime | None,
) -> QuoteParcelResult:
    quoted_at = _iso_now(now)
    estimates: dict[str, ByCarrier] = {pkg.ref: estimate_package(pkg) for pkg in req.packages}

    if req.hazmat:
        packages = [
            ParcelPackageResult(
                ref=pkg.ref,
                units_per_case=pkg.units_per_case,
                estimate=estimates[pkg.ref],
                lines=[],
                cheapest=None,
            )
            for pkg in req.packages
        ]
        errors = [
            ProviderErrorOut(provider=None, code="hazmat_unsupported", message=_HAZMAT_MESSAGE, mode="parcel")
        ]
        return QuoteParcelResult(
            schema_version=1,
            quoted_at=quoted_at,
            lane=req.lane,
            packages=packages,
            errors=errors,
            meta=QuoteMeta(timings_ms={}),
        )

    selected, errors = _select_providers(infos, store, org_id, "parcel", req.providers)
    jobs: list[_Job] = [
        _Job(
            provider=info.name,
            kind="parcel",
            package_ref=pkg.ref,
            environment=cred.environment,
            fn=functools.partial(_call_parcel, info, cred, transports, org_id, req.lane, pkg),
        )
        for info, cred in selected
        for pkg in req.packages
    ]

    timings: dict[str, float] = {}
    lines_by_ref: dict[str, list[RateLine]] = {pkg.ref: [] for pkg in req.packages}
    for job, value, exc, ms in _fan_out(jobs, budget_s):
        timings[job.provider] = timings.get(job.provider, 0.0) + ms
        if exc is not None:
            code, message = _classify_exception(exc)
            if code == "carrier_error":
                quote_http.safe_log_exception(_LOGGER, job.provider, exc)
            errors.append(
                ProviderErrorOut(
                    provider=job.provider,
                    code=code,
                    message=message,
                    mode="parcel",
                    package_ref=job.package_ref,
                )
            )
            continue
        lines_by_ref[job.package_ref].extend(
            line.model_copy(update={"environment": job.environment}) for line in value
        )

    if not any(lines_by_ref.values()) and not errors:
        errors.append(
            ProviderErrorOut(
                provider=None,
                code="not_connected",
                message="No carrier is connected for parcel quotes.",
                mode="parcel",
            )
        )

    packages_out: list[ParcelPackageResult] = []
    for pkg in req.packages:
        lines = _sort_lines(lines_by_ref[pkg.ref])
        cheapest = (
            Cheapest(line_index=0, cost_per_unit_cents=_ceil_div(lines[0].amount_cents, pkg.units_per_case))
            if lines
            else None
        )
        packages_out.append(
            ParcelPackageResult(
                ref=pkg.ref,
                units_per_case=pkg.units_per_case,
                estimate=estimates[pkg.ref],
                lines=lines,
                cheapest=cheapest,
            )
        )

    return QuoteParcelResult(
        schema_version=1,
        quoted_at=quoted_at,
        lane=req.lane,
        packages=packages_out,
        errors=_sort_errors(errors),
        meta=QuoteMeta(timings_ms=timings),
    )


def run_freight(
    org_id: str,
    store: CredentialStore,
    req: QuoteFreightRequest,
    *,
    infos: dict[str, ProviderInfo],
    estimate_freight: Callable[[list[FreightHandlingUnitIn]], FreightEstimate],
    estimate_package: Callable[[ParcelPackageIn], ByCarrier],
    budget_s: float = 15.0,
    transports: dict[str, httpx.BaseTransport] | None = None,
    now: datetime | None = None,
) -> QuoteFreightResult:
    with _quota_slot():
        return _run_freight(
            org_id, store, req, infos, estimate_freight, estimate_package, budget_s, transports, now
        )


def _run_freight(
    org_id: str,
    store: CredentialStore,
    req: QuoteFreightRequest,
    infos: dict[str, ProviderInfo],
    estimate_freight: Callable[[list[FreightHandlingUnitIn]], FreightEstimate],
    estimate_package: Callable[[ParcelPackageIn], ByCarrier],
    budget_s: float,
    transports: dict[str, httpx.BaseTransport] | None,
    now: datetime | None,
) -> QuoteFreightResult:
    quoted_at = _iso_now(now)
    freight_estimate = estimate_freight(req.handling_units)

    if req.hazmat:
        errors = [
            ProviderErrorOut(provider=None, code="hazmat_unsupported", message=_HAZMAT_MESSAGE, mode=None)
        ]
        return QuoteFreightResult(
            schema_version=1,
            quoted_at=quoted_at,
            lane=req.lane,
            estimate=freight_estimate,
            ltl=[],
            ftl=[],
            parcel=None,
            compare=[],
            errors=errors,
            meta=QuoteMeta(timings_ms={}),
        )

    errors: list[ProviderErrorOut] = []
    jobs: list[_Job] = []

    for mode in req.modes:
        selected, select_errors = _select_providers(infos, store, org_id, mode, req.providers)
        errors.extend(select_errors)
        call_fn = _call_ltl if mode == "ltl" else _call_ftl
        for info, cred in selected:
            jobs.append(
                _Job(
                    provider=info.name,
                    kind=mode,
                    package_ref=None,
                    environment=cred.environment,
                    fn=functools.partial(
                        call_fn, info, cred, transports, org_id, req.lane, req.handling_units
                    ),
                )
            )

    if req.parcel_packages:
        parcel_lane = _freight_lane_to_parcel_lane(req.lane)
        selected, select_errors = _select_providers(infos, store, org_id, "parcel", req.providers)
        errors.extend(select_errors)
        for pkg in req.parcel_packages:
            for info, cred in selected:
                jobs.append(
                    _Job(
                        provider=info.name,
                        kind="parcel_mode",
                        package_ref=pkg.ref,
                        environment=cred.environment,
                        fn=functools.partial(_call_parcel, info, cred, transports, org_id, parcel_lane, pkg),
                    )
                )

    timings: dict[str, float] = {}
    ltl_lines: list[RateLine] = []
    ftl_lines: list[RateLine] = []
    parcel_lines_by_ref: dict[str, list[RateLine]] = {pkg.ref: [] for pkg in (req.parcel_packages or [])}

    for job, value, exc, ms in _fan_out(jobs, budget_s):
        timings[job.provider] = timings.get(job.provider, 0.0) + ms
        if exc is not None:
            code, message = _classify_exception(exc)
            if code == "carrier_error":
                quote_http.safe_log_exception(_LOGGER, job.provider, exc)
            err_mode = job.kind if job.kind in ("ltl", "ftl") else "parcel"
            errors.append(
                ProviderErrorOut(
                    provider=job.provider,
                    code=code,
                    message=message,
                    mode=err_mode,
                    package_ref=job.package_ref,
                )
            )
            continue
        lines = [line.model_copy(update={"environment": job.environment}) for line in value]
        if job.kind == "ltl":
            ltl_lines.extend(lines)
        elif job.kind == "ftl":
            ftl_lines.extend(lines)
        else:
            parcel_lines_by_ref[job.package_ref].extend(lines)

    ltl_lines = _sort_lines(ltl_lines)
    ftl_lines = _sort_lines(ftl_lines)

    for mode in req.modes:
        mode_lines = ltl_lines if mode == "ltl" else ftl_lines
        mode_errors = [err for err in errors if err.mode == mode]
        if not mode_lines and not mode_errors:
            errors.append(
                ProviderErrorOut(
                    provider=None,
                    code="not_connected",
                    message=f"No carrier is connected for {mode} quotes.",
                    mode=mode,
                )
            )

    # R19 (task 7 concern): a freight request's `parcel_packages` sub-mode
    # gets the same "nothing connected" treatment as ltl/ftl above -- it
    # must never silently return `parcel: {lines: [], ...}` with zero
    # errors, which told the caller nothing about *why* nothing quoted.
    if req.parcel_packages:
        parcel_errors = [err for err in errors if err.mode == "parcel"]
        if not any(parcel_lines_by_ref.values()) and not parcel_errors:
            errors.append(
                ProviderErrorOut(
                    provider=None,
                    code="not_connected",
                    message="No carrier is connected for parcel quotes.",
                    mode="parcel",
                )
            )

    parcel_mode_result: ParcelModeResult | None = None
    if req.parcel_packages:
        scaled_lines: list[RateLine] = []
        for pkg in req.parcel_packages:
            candidates = parcel_lines_by_ref.get(pkg.ref, [])
            if not candidates:
                continue
            cheapest = min(candidates, key=lambda line: (line.amount_cents, line.provider, line.service_code))
            note = f"{pkg.count} x single-parcel rate (estimate)"
            scaled_lines.append(
                cheapest.model_copy(
                    update={
                        "amount_cents": cheapest.amount_cents * pkg.count,
                        "basis": "scaled_estimate",
                        "package_ref": pkg.ref,
                        "notes": [*cheapest.notes, note],
                    }
                )
            )
        total_cents = sum(line.amount_cents for line in scaled_lines)
        total_count = sum(pkg.count for pkg in req.parcel_packages)
        parcel_mode_result = ParcelModeResult(
            lines=scaled_lines,
            total_cents=total_cents,
            count_note=f"{total_count} x single-parcel rate (estimate)",
        )

    compare: list[CompareEntry] = []
    if "ltl" in req.modes:
        entry = _mode_compare("ltl", ltl_lines, req.total_units)
        if entry:
            compare.append(entry)
    if "ftl" in req.modes:
        entry = _mode_compare("ftl", ftl_lines, req.total_units)
        if entry:
            compare.append(entry)
    if parcel_mode_result and parcel_mode_result.lines:
        entry = _mode_compare("parcel", parcel_mode_result.lines, req.total_units)
        if entry:
            compare.append(entry)

    return QuoteFreightResult(
        schema_version=1,
        quoted_at=quoted_at,
        lane=req.lane,
        estimate=freight_estimate,
        ltl=ltl_lines,
        ftl=ftl_lines,
        parcel=parcel_mode_result,
        compare=compare,
        errors=_sort_errors(errors),
        meta=QuoteMeta(timings_ms=timings),
    )
