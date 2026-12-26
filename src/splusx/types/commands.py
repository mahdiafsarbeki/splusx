"""BotCommand, BotCommandScope, and WebhookInfo models for Soroush Plus."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from splusx.types.base import ChatId, SPlusModel


class BotCommand(SPlusModel):
    """Represents a bot command shown in the chat menu."""

    command: str = Field(min_length=1, max_length=32, pattern=r"^[a-z0-9_]+$")
    description: str = Field(min_length=1, max_length=256)


class BotCommandScopeDefault(SPlusModel):
    """Default scope of bot commands."""

    type: Literal["default"] = "default"


class BotCommandScopeAllPrivateChats(SPlusModel):
    """Scope covering all private chats."""

    type: Literal["all_private_chats"] = "all_private_chats"


class BotCommandScopeChat(SPlusModel):
    """Scope covering a specific chat."""

    type: Literal["chat"] = "chat"
    chat_id: ChatId


BotCommandScope = (
    BotCommandScopeDefault
    | BotCommandScopeAllPrivateChats
    | BotCommandScopeChat
)


class WebhookInfo(SPlusModel):
    """Describes the current status of a webhook."""

    url: str
    has_custom_certificate: bool
    pending_update_count: int
    ip_address: str | None = None
    last_error_date: int | None = None
    last_error_message: str | None = None
    max_connections: int | None = None
    allowed_updates: list[str] | None = None
