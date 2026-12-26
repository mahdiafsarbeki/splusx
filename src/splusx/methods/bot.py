"""Bot identity, lifecycle, and menu command methods."""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import Field

from splusx.methods.base import BaseMethod
from splusx.types.commands import BotCommand, BotCommandScope
from splusx.types.user import User


class GetMe(BaseMethod[User]):
    """Test bot authentication token and fetch basic bot info."""

    __api_method__: ClassVar[str] = "getMe"
    __response_type__: ClassVar[type[User]] = User


class LogOut(BaseMethod[bool]):
    """Log out from the cloud Bot API server before launching the bot locally."""

    __api_method__: ClassVar[str] = "logOut"
    __response_type__: ClassVar[type[bool]] = bool


class Close(BaseMethod[bool]):
    """Close the bot instance before moving it from one local server to another."""

    __api_method__: ClassVar[str] = "close"
    __response_type__: ClassVar[type[bool]] = bool


class SetMyCommands(BaseMethod[bool]):
    """Change the list of the bot's commands (up to 100 commands)."""

    __api_method__: ClassVar[str] = "setMyCommands"
    __response_type__: ClassVar[type[bool]] = bool

    commands: list[BotCommand] = Field(max_length=100)
    scope: BotCommandScope | None = None
    language_code: str | None = Field(default=None, max_length=2)


class DeleteMyCommands(BaseMethod[bool]):
    """Delete the list of the bot's commands for the given scope and language."""

    __api_method__: ClassVar[str] = "deleteMyCommands"
    __response_type__: ClassVar[type[bool]] = bool

    scope: BotCommandScope | None = None
    language_code: str | None = Field(default=None, max_length=2)


class GetMyCommands(BaseMethod[list[BotCommand]]):
    """Get the current list of the bot's commands for the given scope and language."""

    __api_method__: ClassVar[str] = "getMyCommands"
    __response_type__: ClassVar[Any] = list[BotCommand]

    scope: BotCommandScope | None = None
    language_code: str | None = Field(default=None, max_length=2)
