"""Provider adapter interfaces and the lazy registry (spec §4.1).

An adapter never raises anything but `ProviderError` to the engine; the
engine wraps anything else as `carrier_error` and logs only the exception
type name (A-I7).
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import httpx

from ..models import FreightHandlingUnitIn, FreightLane, Lane, ParcelPackageIn, RateLine
from ..types import StoredCredential


class TokenSource(Protocol):
    """What adapters need from the token cache (implemented in quotes/http.py)."""

    def get(
        self, org_id: str, provider: str, environment: str, fetch: Callable[[], tuple[str, int]]
    ) -> str: ...
    def clear(self, org_id: str, provider: str) -> None: ...


@dataclass(frozen=True)
class CallContext:
    client: httpx.Client  # already allow-listed for this provider + environment
    cred: StoredCredential
    org_id: str
    tokens: TokenSource


class ParcelProvider(Protocol):
    name: str

    def parcel_rates(self, ctx: CallContext, lane: Lane, pkg: ParcelPackageIn) -> list[RateLine]: ...

    def test_connection(self, ctx: CallContext) -> str:
        """The cheapest authenticated call; returns a short OK message or raises ProviderError."""
        ...


class FreightProvider(Protocol):
    name: str

    def ltl_rates(
        self, ctx: CallContext, lane: FreightLane, units: list[FreightHandlingUnitIn]
    ) -> list[RateLine]: ...

    def ftl_rates(
        self, ctx: CallContext, lane: FreightLane, units: list[FreightHandlingUnitIn]
    ) -> list[RateLine]: ...

    def test_connection(self, ctx: CallContext) -> str: ...
