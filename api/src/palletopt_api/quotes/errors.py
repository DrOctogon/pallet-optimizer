"""Provider error type and the error-code vocabulary (spec §4.4)."""

from typing import Literal

ErrorCode = Literal[
    "not_connected",
    "provider_not_available",
    "hazmat_unsupported",
    "quotes_busy",
    "auth_failed",
    "env_mismatch",
    "invalid_request",
    "no_rates",
    "rate_limited",
    "timeout",
    "blocked_host",
    "carrier_unavailable",
    "carrier_error",
]

ERROR_CODES: frozenset[str] = frozenset(ErrorCode.__args__)  # type: ignore[attr-defined]

MAX_CARRIER_MESSAGE = 300


class ProviderError(Exception):
    """Raised by an adapter for any failure. Never carries a secret: the
    message is a carrier-safe summary, trimmed to 300 characters."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        http_status: int | None = None,
        retry_after_s: int | None = None,
    ) -> None:
        if code not in ERROR_CODES:
            raise ValueError(f"unknown provider error code {code!r}")
        super().__init__(code)
        self.code = code
        self.message = message[:MAX_CARRIER_MESSAGE]
        self.http_status = http_status
        self.retry_after_s = retry_after_s

    def __repr__(self) -> str:
        return f"ProviderError(code={self.code!r}, http_status={self.http_status!r})"
