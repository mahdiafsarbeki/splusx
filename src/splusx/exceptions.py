"""Exception hierarchy for splusx."""

from __future__ import annotations

from typing import Any


class SPlusError(Exception):
    """Base exception for all splusx errors."""


class SPlusConfigError(SPlusError):
    """Raised when configuration or bot token is invalid."""


class SPlusNetworkError(SPlusError):
    """Raised on network failures, timeouts, or connection resets."""

    def __init__(self, message: str, *, method: str | None = None, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.method = method
        self.cause = cause


class SPlusDecodeError(SPlusError):
    """Raised when the server returns malformed JSON or an unexpected payload."""

    def __init__(self, message: str, *, method: str | None = None, raw_text: str | None = None) -> None:
        super().__init__(message)
        self.method = method
        self.raw_text = raw_text


class SPlusAPIError(SPlusError):
    """Raised when Soroush Plus API responds with ok=False or an HTTP error."""

    def __init__(
        self,
        description: str,
        *,
        method: str,
        error_code: int | None = None,
        retry_after: int | None = None,
        raw_response: dict[str, Any] | None = None,
    ) -> None:
        code_part = f"[{error_code}] " if error_code is not None else ""
        super().__init__(f"{method} failed: {code_part}{description}")
        self.method = method
        self.error_code = error_code
        self.description = description
        self.retry_after = retry_after
        self.raw_response = raw_response


class SPlusRateLimitError(SPlusAPIError):
    """Raised when rate limited (HTTP 429 or retry_after provided)."""


class SPlusUnauthorizedError(SPlusAPIError):
    """Raised when the bot token is rejected (HTTP 401)."""


class SPlusBadRequestError(SPlusAPIError):
    """Raised on client-side bad request errors (HTTP 400)."""


class SPlusServerError(SPlusAPIError):
    """Raised on server-side errors (HTTP 5xx, including non-JSON gateway errors)."""


def build_api_error(
    *,
    method: str,
    description: str,
    error_code: int | None = None,
    retry_after: int | None = None,
    raw_response: dict[str, Any] | None = None,
) -> SPlusAPIError:
    """Select the most specific SPlusAPIError subclass for an API failure."""
    kwargs: dict[str, Any] = {
        "method": method,
        "error_code": error_code,
        "retry_after": retry_after,
        "raw_response": raw_response,
    }
    if error_code == 429 or retry_after is not None:
        return SPlusRateLimitError(description, **kwargs)
    if error_code == 401:
        return SPlusUnauthorizedError(description, **kwargs)
    if error_code == 400:
        return SPlusBadRequestError(description, **kwargs)
    if error_code is not None and error_code >= 500:
        return SPlusServerError(description, **kwargs)
    return SPlusAPIError(description, **kwargs)
