"""Update retrieval and webhook configuration methods."""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import Field

from splusx.methods.base import BaseMethod
from splusx.types.base import InputFile
from splusx.types.commands import WebhookInfo
from splusx.types.update import Update


class GetUpdates(BaseMethod[list[Update]]):
    """Receive incoming updates using long polling."""

    __api_method__: ClassVar[str] = "getUpdates"
    __response_type__: ClassVar[Any] = list[Update]

    offset: int | None = None
    limit: int | None = Field(default=None, ge=1, le=100)
    timeout: int | None = Field(default=None, ge=0)
    allowed_updates: list[str] | None = None

    def request_timeout(self, default_timeout: float) -> float:
        if self.timeout and self.timeout > 0:
            return max(default_timeout, float(self.timeout) + 10.0)
        return default_timeout


class SetWebhook(BaseMethod[bool]):
    """Specify an HTTPS URL to receive incoming updates via outgoing webhook."""

    __api_method__: ClassVar[str] = "setWebhook"
    __response_type__: ClassVar[type[bool]] = bool

    url: str
    certificate: InputFile | None = None
    ip_address: str | None = None
    max_connections: int | None = Field(default=None, ge=1, le=100)
    allowed_updates: list[str] | None = None
    drop_pending_updates: bool | None = None


class DeleteWebhook(BaseMethod[bool]):
    """Remove webhook integration to switch back to getUpdates."""

    __api_method__: ClassVar[str] = "deleteWebhook"
    __response_type__: ClassVar[type[bool]] = bool

    drop_pending_updates: bool | None = None


class GetWebhookInfo(BaseMethod[WebhookInfo]):
    """Get current webhook status."""

    __api_method__: ClassVar[str] = "getWebhookInfo"
    __response_type__: ClassVar[type[WebhookInfo]] = WebhookInfo
