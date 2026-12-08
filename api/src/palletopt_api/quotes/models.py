"""Quote wire models (spec §4.2-4.3, §6). Frozen, `extra="forbid"`.

Money is integer cents plus an ISO currency everywhere (C8). Dates are
ISO strings on the wire. Validation that needs a clock (ship/pickup date
within today..today+30) is done in the routes, not here.
"""

from datetime import date
from typing import Literal

import pydantic_core
from palletopt_solver.shipping.models import ByCarrier, HandlingUnitEstimate, ShipmentEstimate
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .types import FAKE_PROVIDER, PROVIDERS

ZIP_PATTERN = r"^\d{5}(-\d{4})?$"
MAX_PARCEL_PACKAGES = 5
MAX_FREIGHT_LINES = 20
MAX_FREIGHT_PALLETS = 2000
MAX_ORDER_PARCEL_PACKAGES = 10  # controller ruling R1: bounds freight-request fan-out
MAX_ORDER_PARCEL_CASES = 200

# R18/M2: a request's `providers` filter must name real providers (known
# to this process; the fake carrier counts even when it isn't currently
# enabled -- that's an availability question for the engine, not a
# naming-validity one). A typo'd/unknown name is a 422, not a silent
# empty-result filter.
_KNOWN_PROVIDER_NAMES = frozenset(PROVIDERS) | {FAKE_PROVIDER.name}


def _check_known_providers(v: list[str] | None) -> list[str] | None:
    if v is None:
        return v
    unknown = sorted(set(v) - _KNOWN_PROVIDER_NAMES)
    if unknown:
        raise ValueError(f"unknown provider name(s): {', '.join(unknown)}")
    return v


Tool = Literal["case", "pallet", "mixed"]
QuoteMode = Literal["parcel", "ltl", "ftl"]
RateKind = Literal["account", "list", "retail"]
Basis = Literal["quoted", "scaled_estimate"]
Accessorial = Literal[
    "liftgate_pickup",
    "liftgate_delivery",
    "residential_delivery",
    "limited_access_pickup",
    "limited_access_delivery",
    "inside_delivery",
    "appointment",
]


class _Wire(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _loc_error(model: str, loc: tuple, value: object, message: str) -> pydantic_core.ValidationError:
    return pydantic_core.ValidationError.from_exception_data(
        model,
        [{"type": "value_error", "loc": loc, "input": value, "ctx": {"error": ValueError(message)}}],
    )


# --- lanes ------------------------------------------------------------------


class Lane(_Wire):
    from_zip: str = Field(pattern=ZIP_PATTERN)
    to_zip: str = Field(pattern=ZIP_PATTERN)
    residential: bool = False
    ship_date: date | None = None
    # Optional; used only by FedEx when it needs them (spec §3.1a G-FP).
    from_city: str | None = Field(default=None, max_length=60)
    from_state: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    to_city: str | None = Field(default=None, max_length=60)
    to_state: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")


class FreightLane(_Wire):
    from_zip: str = Field(pattern=ZIP_PATTERN)
    to_zip: str = Field(pattern=ZIP_PATTERN)
    pickup_date: date
    accessorials: list[Accessorial] = Field(default_factory=list)

    @field_validator("accessorials")
    @classmethod
    def _unique(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("accessorials must not repeat")
        return v


# --- requests -----------------------------------------------------------------


class ParcelPackageIn(_Wire):
    ref: str = Field(min_length=1, max_length=120)
    length_mm: float = Field(ge=1, le=20000)
    width_mm: float = Field(ge=1, le=20000)
    height_mm: float = Field(ge=1, le=20000)
    weight_kg: float = Field(gt=0, le=50000)
    units_per_case: int = Field(ge=1, le=1_000_000)


class OrderParcelPackageIn(ParcelPackageIn):
    """A distinct case size in an order quoted as parcels (spec §1.3)."""

    count: int = Field(ge=1, le=MAX_ORDER_PARCEL_CASES)


class QuoteParcelRequest(_Wire):
    schema_version: Literal[1]
    tool: Tool
    lane: Lane
    packages: list[ParcelPackageIn] = Field(min_length=1, max_length=MAX_PARCEL_PACKAGES)
    providers: list[str] | None = None
    hazmat: bool = False

    @field_validator("providers")
    @classmethod
    def _known_providers(cls, v: list[str] | None) -> list[str] | None:
        return _check_known_providers(v)


class FreightHandlingUnitIn(_Wire):
    ref: str = Field(min_length=1, max_length=120)
    length_mm: float = Field(ge=1, le=20000)
    width_mm: float = Field(ge=1, le=20000)
    height_mm: float = Field(ge=1, le=20000)
    weight_kg: float = Field(gt=0, le=50000)
    count: int = Field(ge=1, le=MAX_FREIGHT_PALLETS)
    stackable: bool = False


class QuoteFreightRequest(_Wire):
    schema_version: Literal[1]
    tool: Tool
    hazmat: bool = False
    lane: FreightLane
    handling_units: list[FreightHandlingUnitIn] = Field(min_length=1, max_length=MAX_FREIGHT_LINES)
    modes: list[Literal["ltl", "ftl"]] = Field(min_length=1, max_length=2)
    total_units: int | None = Field(default=None, ge=1)
    parcel_packages: list[OrderParcelPackageIn] | None = Field(
        default=None, max_length=MAX_ORDER_PARCEL_PACKAGES
    )
    providers: list[str] | None = None

    @field_validator("providers")
    @classmethod
    def _known_providers(cls, v: list[str] | None) -> list[str] | None:
        return _check_known_providers(v)

    @model_validator(mode="after")
    def _totals(self) -> "QuoteFreightRequest":
        if len(set(self.modes)) != len(self.modes):
            raise _loc_error("QuoteFreightRequest", ("modes",), self.modes, "modes must not repeat")
        total = sum(hu.count for hu in self.handling_units)
        if total > MAX_FREIGHT_PALLETS:
            raise _loc_error(
                "QuoteFreightRequest",
                ("handling_units",),
                total,
                f"{total} pallets is over the limit of {MAX_FREIGHT_PALLETS}",
            )
        if self.parcel_packages:
            cases = sum(p.count for p in self.parcel_packages)
            if cases > MAX_ORDER_PARCEL_CASES:
                raise _loc_error(
                    "QuoteFreightRequest",
                    ("parcel_packages",),
                    cases,
                    f"{cases} cases is over the parcel-mode limit of {MAX_ORDER_PARCEL_CASES}",
                )
        return self


# --- results ------------------------------------------------------------------


class RateLine(_Wire):
    provider: str
    carrier: str
    service_code: str
    service_name: str
    amount_cents: int = Field(ge=0)
    currency: str = Field(min_length=3, max_length=3)
    transit_days: int | None = None
    delivery_date: str | None = None  # ISO date
    rate_kind: RateKind
    environment: Literal["test", "production"]
    billable_weight_lb: float | None = None
    quote_id: str | None = None
    expires_at: str | None = None  # ISO datetime
    package_ref: str | None = None
    notes: list[str] = Field(default_factory=list)
    basis: Basis = "quoted"


class ProviderErrorOut(_Wire):
    provider: str | None
    code: str
    message: str
    mode: QuoteMode | None = None
    package_ref: str | None = None
    retry_after_s: int | None = None


class Cheapest(_Wire):
    line_index: int
    cost_per_unit_cents: int


class ParcelPackageResult(_Wire):
    ref: str
    units_per_case: int
    estimate: ByCarrier
    lines: list[RateLine]
    cheapest: Cheapest | None


class QuoteMeta(_Wire):
    timings_ms: dict[str, float]


class QuoteParcelResult(_Wire):
    schema_version: Literal[1]
    quoted_at: str  # ISO datetime, UTC
    lane: Lane
    packages: list[ParcelPackageResult]
    errors: list[ProviderErrorOut]
    meta: QuoteMeta


class CompareEntry(_Wire):
    mode: QuoteMode
    total_cents: int
    cost_per_unit_cents: int | None
    provider: str
    service_name: str
    basis: Basis


class ParcelModeResult(_Wire):
    lines: list[RateLine]  # one cheapest line per package, scaled: amount_cents = single-case rate x count
    total_cents: int
    count_note: str  # e.g. "54 x single-parcel rate (estimate)"


class FreightEstimate(_Wire):
    handling_units: list[HandlingUnitEstimate]
    shipment: ShipmentEstimate


class QuoteFreightResult(_Wire):
    schema_version: Literal[1]
    quoted_at: str
    lane: FreightLane
    estimate: FreightEstimate
    ltl: list[RateLine]
    ftl: list[RateLine]
    parcel: ParcelModeResult | None
    compare: list[CompareEntry]
    errors: list[ProviderErrorOut]
    meta: QuoteMeta


# --- carriers routes (spec §3.3) ------------------------------------------------------


class CarrierPut(_Wire):
    environment: Literal["test", "production"]
    fields: dict[str, str] = Field(default_factory=dict)


class CarrierLastTest(_Wire):
    ok: bool
    at: str
    message: str


class CarrierStatus(_Wire):
    provider: str
    label: str
    modes: list[QuoteMode]
    connected: bool
    environment: Literal["test", "production"] | None
    hint: str | None  # last 4 characters of the main secret
    fields_set: list[str]
    last_test: CarrierLastTest | None
    gates: dict[str, str]  # mode -> reason, for gated modes
    help_text: str
    signup_url: str


class CarrierTestResult(_Wire):
    ok: bool
    message: str
    mode_reported: str | None = None


# --- lanes & history (spec §6) ------------------------------------------------------------


class SavedLaneIn(_Wire):
    name: str = Field(min_length=1, max_length=80)
    from_zip: str = Field(pattern=ZIP_PATTERN)
    to_zip: str = Field(pattern=ZIP_PATTERN)
    residential: bool = False
    accessorials: list[Accessorial] = Field(default_factory=list)


class SavedLane(SavedLaneIn):
    id: str
    created_at: str


class HistorySummary(_Wire):
    id: str
    created_at: str
    tool: Tool
    kind: Literal["parcel", "freight"]
    from_zip: str
    to_zip: str
    cheapest_cents: int | None
    providers: list[str]


class HistoryPage(_Wire):
    items: list[HistorySummary]
    total: int


class HistoryEntry(_Wire):
    id: str
    created_at: str
    tool: Tool
    kind: Literal["parcel", "freight"]
    request: dict
    response: dict
