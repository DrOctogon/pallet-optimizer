"""Deterministic fake carrier provider for tests, e2e and visual QA (C10).

Only importable when `PALLETOPT_QUOTES_FAKE=1` — the adapter registry
(`quotes/providers/__init__.py`) won't even try to import this module
otherwise, but this module also refuses the import itself, so any other
import path (a stray `from ... import fake`) fails loudly too.

**Formulas** (deterministic; no randomness, no network):

- **Billable weight** for any package/handling-unit-shaped input (one with
  `length_mm`/`width_mm`/`height_mm`/`weight_kg`) is
  `max(actual_lb_up, dim_lb)`, where `actual_lb_up` rounds the exact pound
  weight up (`palletopt_solver.shipping.units.lb_up(lb(weight_kg))`) and
  `dim_lb = ceil(l * w * h / 139)` from the whole-inch dims
  (`palletopt_solver.shipping.units.inch_up`), echoing the UPS ÷139
  divisor used elsewhere in this phase so the fake's numbers are in the
  same ballpark as a real carrier's.
- **Parcel**: `base_cents = 795` plus `37` cents per billable lb, in two
  services:
  - `FAKE_GROUND`: `795 + 37 * billable_lb`;
  - `FAKE_EXPRESS`: `2.2 x` the ground amount, half-up to the cent.
  A residential lane (`Lane.residential`) adds the note
  `"Residential $4.95"` (informational only — it does not change the
  amount, matching how some real carriers itemise a surcharge after the
  fact rather than before quoting).
- **LTL**: `base_cents = 18_000` per handling-unit line, plus `420` cents
  per total billable lb across every unit (summed, `count`-weighted); one
  service `FAKE_LTL`.
- **FTL**: a flat `base_cents = 95_000` plus `150` cents per
  mile-equivalent, taken as `abs(int(to_zip[:5]) - int(from_zip[:5]))`
  capped at 3,000; one service `FAKE_FTL`.

Every line is `rate_kind="account"`, `currency="USD"`, and `environment`
is the connected credential's environment (so the UI's TEST badge still
shows correctly in e2e, which always connects the fake provider in
`test`).
"""

import math
import os

if os.environ.get("PALLETOPT_QUOTES_FAKE") != "1":
    raise ImportError(
        "palletopt_api.quotes.providers.fake is only importable when PALLETOPT_QUOTES_FAKE=1 (C10)"
    )

from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

from palletopt_solver.shipping.units import inch_up, lb, lb_up

from ..models import FreightHandlingUnitIn, FreightLane, Lane, ParcelPackageIn, RateLine
from .base import CallContext

_PARCEL_BASE_CENTS = 795
_PARCEL_PER_LB_CENTS = 37
_PARCEL_EXPRESS_MULTIPLIER = Decimal("2.2")
_RESIDENTIAL_NOTE = "Residential $4.95"

_LTL_BASE_CENTS = 18_000
_LTL_PER_LB_CENTS = 420

_FTL_BASE_CENTS = 95_000
_FTL_PER_MILE_CENTS = 150
_FTL_MAX_MILES = 3000

_DIM_DIVISOR = 139


class _DimWeighable(Protocol):
    length_mm: float
    width_mm: float
    height_mm: float
    weight_kg: float


def _billable_lb(obj: _DimWeighable) -> int:
    actual_lb_up = lb_up(lb(obj.weight_kg))
    longest, second, third = sorted(
        (inch_up(obj.length_mm), inch_up(obj.width_mm), inch_up(obj.height_mm)), reverse=True
    )
    dim_lb = math.ceil((longest * second * third) / _DIM_DIVISOR)
    return max(actual_lb_up, dim_lb)


def _half_up_cents(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_HALF_UP))


def _lane_miles(lane: FreightLane) -> int:
    return min(_FTL_MAX_MILES, abs(int(lane.to_zip[:5]) - int(lane.from_zip[:5])))


class FakeProvider:
    """Deterministic parcel/LTL/FTL rates for tests, e2e and visual QA."""

    name = "fake"

    def parcel_rates(self, ctx: CallContext, lane: Lane, pkg: ParcelPackageIn) -> list[RateLine]:
        billable_lb = _billable_lb(pkg)
        ground_cents = _PARCEL_BASE_CENTS + _PARCEL_PER_LB_CENTS * billable_lb
        express_cents = _half_up_cents(Decimal(ground_cents) * _PARCEL_EXPRESS_MULTIPLIER)
        notes = [_RESIDENTIAL_NOTE] if lane.residential else []
        environment = ctx.cred.environment
        return [
            RateLine(
                provider=self.name,
                carrier="FAKE",
                service_code="FAKE_GROUND",
                service_name="Fake Ground",
                amount_cents=ground_cents,
                currency="USD",
                transit_days=5,
                rate_kind="account",
                environment=environment,
                package_ref=pkg.ref,
                notes=list(notes),
            ),
            RateLine(
                provider=self.name,
                carrier="FAKE",
                service_code="FAKE_EXPRESS",
                service_name="Fake Express",
                amount_cents=express_cents,
                currency="USD",
                transit_days=1,
                rate_kind="account",
                environment=environment,
                package_ref=pkg.ref,
                notes=list(notes),
            ),
        ]

    def ltl_rates(
        self, ctx: CallContext, lane: FreightLane, units: list[FreightHandlingUnitIn]
    ) -> list[RateLine]:
        total_lb = sum(_billable_lb(unit) * unit.count for unit in units)
        amount_cents = _LTL_BASE_CENTS * max(1, len(units)) + _LTL_PER_LB_CENTS * total_lb
        return [
            RateLine(
                provider=self.name,
                carrier="FAKE",
                service_code="FAKE_LTL",
                service_name="Fake LTL",
                amount_cents=amount_cents,
                currency="USD",
                transit_days=4,
                rate_kind="account",
                environment=ctx.cred.environment,
            )
        ]

    def ftl_rates(
        self, ctx: CallContext, lane: FreightLane, units: list[FreightHandlingUnitIn]
    ) -> list[RateLine]:
        amount_cents = _FTL_BASE_CENTS + _FTL_PER_MILE_CENTS * _lane_miles(lane)
        return [
            RateLine(
                provider=self.name,
                carrier="FAKE",
                service_code="FAKE_FTL",
                service_name="Fake FTL",
                amount_cents=amount_cents,
                currency="USD",
                transit_days=3,
                rate_kind="account",
                environment=ctx.cred.environment,
            )
        ]

    def test_connection(self, ctx: CallContext) -> str:
        return "Fake carrier OK"
