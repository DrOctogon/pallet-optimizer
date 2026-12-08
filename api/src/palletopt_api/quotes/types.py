"""Credential types and the static provider registry (spec §3.1, §3.1a, §3.2, §9).

`PROVIDERS` is data: fields, which are secret, modes, allow-listed hosts
per environment (API and OAuth), the user help text, and the gate that
keeps a mode unavailable even when credentials are saved. Adapters and
the HTTP allow-list read hosts ONLY from here.
"""

from dataclasses import dataclass, field
from typing import Literal, Protocol

Environment = Literal["test", "production"]
Mode = Literal["parcel", "ltl", "ftl"]


@dataclass(frozen=True)
class StoredCredential:
    provider: str
    environment: Environment
    fields: dict[str, str]
    secret_fields: frozenset[str] = field(default_factory=frozenset)

    def __repr__(self) -> str:  # never show a secret, even in a traceback
        shown = {k: ("****" if k in self.secret_fields else v) for k, v in self.fields.items()}
        return (
            f"StoredCredential(provider={self.provider!r}, environment={self.environment!r}, "
            f"fields={shown!r})"
        )

    __str__ = __repr__


@dataclass(frozen=True)
class LastTest:
    ok: bool
    at: str  # ISO timestamp
    message: str


class CredentialStore(Protocol):
    def get(self, org_id: str, provider: str) -> StoredCredential | None: ...
    def put(self, org_id: str, provider: str, cred: StoredCredential) -> None: ...
    def delete(self, org_id: str, provider: str) -> None: ...
    def list(self, org_id: str) -> "list[StoredCredential]": ...
    def record_test(self, org_id: str, provider: str, result: LastTest) -> None: ...
    def last_test(self, org_id: str, provider: str) -> LastTest | None: ...


@dataclass(frozen=True)
class Hosts:
    api: str
    oauth: str | None = None
    alternates: tuple[str, ...] = ()  # tried once on DNS/404 failure (USPS, spec §3.1a)


@dataclass(frozen=True)
class ProviderInfo:
    name: str
    label: str
    modes: tuple[Mode, ...]
    fields: tuple[str, ...]  # all accepted field names
    required_fields: tuple[str, ...]
    secret_fields: frozenset[str]
    hint_field: str  # whose last 4 characters are shown
    hosts: dict[Environment, Hosts]
    help_text: str
    signup_url: str
    # mode -> one-line reason it can't quote yet (spec §3.1a gates). A gated
    # mode returns `provider_not_available` even when credentials are saved.
    gated_modes: dict[Mode, str] = field(default_factory=dict)


PROVIDERS: dict[str, ProviderInfo] = {
    "easypost": ProviderInfo(
        name="easypost",
        label="EasyPost",
        modes=("parcel",),
        fields=("api_key",),
        required_fields=("api_key",),
        secret_fields=frozenset({"api_key"}),
        hint_field="api_key",
        hosts={"test": Hosts(api="api.easypost.com"), "production": Hosts(api="api.easypost.com")},
        help_text="EasyPost: paste an API key from your EasyPost dashboard (Test keys give test rates).",
        signup_url="https://app.easypost.com/signup",
    ),
    "usps": ProviderInfo(
        name="usps",
        label="USPS",
        modes=("parcel",),
        fields=("client_id", "client_secret"),
        required_fields=("client_id", "client_secret"),
        secret_fields=frozenset({"client_secret"}),
        hint_field="client_secret",
        hosts={
            "test": Hosts(
                api="apis-tem.usps.com", oauth="apis-tem.usps.com", alternates=("api-tem.private.usps.com",)
            ),
            "production": Hosts(
                api="apis.usps.com", oauth="apis.usps.com", alternates=("api.private.usps.com",)
            ),
        },
        help_text=(
            "USPS: register a free app at the USPS developer portal and request the Domestic Prices API. "
            "Production prices need a USPS business account linked to it."
        ),
        signup_url="https://developers.usps.com/",
    ),
    "fedex": ProviderInfo(
        name="fedex",
        label="FedEx",
        modes=("parcel", "ltl"),
        fields=("client_id", "client_secret", "account_number", "freight_account_number"),
        required_fields=("client_id", "client_secret", "account_number"),
        secret_fields=frozenset({"client_secret"}),
        hint_field="client_secret",
        hosts={
            "test": Hosts(api="apis-sandbox.fedex.com", oauth="apis-sandbox.fedex.com"),
            "production": Hosts(api="apis.fedex.com", oauth="apis.fedex.com"),
        },
        help_text=(
            "FedEx: create a free developer project (Rate API and Freight LTL API) for sandbox keys. "
            "Production needs a FedEx account number, and LTL a FedEx Freight account."
        ),
        signup_url="https://developer.fedex.com/",
        gated_modes={"ltl": "FedEx Freight: available after connection setup"},
    ),
    "loadsmart": ProviderInfo(
        name="loadsmart",
        label="Loadsmart",
        modes=("ftl",),
        fields=("client_id", "client_secret"),
        required_fields=("client_id", "client_secret"),
        secret_fields=frozenset({"client_secret"}),
        hint_field="client_secret",
        hosts={
            "test": Hosts(api="api.sandbox.loadsmart.com", oauth="api.sandbox.loadsmart.com"),
            "production": Hosts(api="api.loadsmart.com", oauth="api.loadsmart.com"),
        },
        help_text=(
            "Loadsmart: create a ShipperGuide shipper account, then ask your Account Manager for API access "
            "(they issue a Client ID and Secret)."
        ),
        signup_url="https://app.shipper.guide/signup",
        gated_modes={"ftl": "Live truckload quotes: available after Loadsmart API access"},
    ),
}

# Only registered when PALLETOPT_QUOTES_FAKE=1 (C10); see providers/__init__.py.
FAKE_PROVIDER = ProviderInfo(
    name="fake",
    label="Test carrier (fake)",
    modes=("parcel", "ltl", "ftl"),
    fields=("api_key",),
    required_fields=("api_key",),
    secret_fields=frozenset({"api_key"}),
    hint_field="api_key",
    hosts={"test": Hosts(api="fake.invalid"), "production": Hosts(api="fake.invalid")},
    help_text="Test carrier: deterministic fake rates for development and e2e only.",
    signup_url="https://example.invalid/",
)


def provider_infos(fake_enabled: bool) -> dict[str, ProviderInfo]:
    """The providers visible in this process (the fake only when enabled)."""
    if fake_enabled:
        return {**PROVIDERS, "fake": FAKE_PROVIDER}
    return dict(PROVIDERS)
