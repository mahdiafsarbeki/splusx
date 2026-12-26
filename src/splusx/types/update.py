"""Update model for incoming Soroush Plus events."""

from __future__ import annotations

from splusx.types.base import SPlusModel
from splusx.types.keyboards import CallbackQuery
from splusx.types.message import Message


class Update(SPlusModel):
    """Represents an incoming update from getUpdates or Webhook."""

    update_id: int
    message: Message | None = None
    edited_message: Message | None = None
    callback_query: CallbackQuery | None = None

    @property
    def event_type(self) -> str:
        """Return the active update field name ('message', 'edited_message', 'callback_query', or 'unknown')."""
        if self.message is not None:
            return "message"
        if self.edited_message is not None:
            return "edited_message"
        if self.callback_query is not None:
            return "callback_query"
        return "unknown"
