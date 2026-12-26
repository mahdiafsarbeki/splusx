"""Callback query response methods."""

from __future__ import annotations

from typing import ClassVar

from pydantic import Field

from splusx.methods.base import BaseMethod


class AnswerCallbackQuery(BaseMethod[bool]):
    """Send answers to callback queries sent from inline keyboards."""

    __api_method__: ClassVar[str] = "answerCallbackQuery"
    __response_type__: ClassVar[type[bool]] = bool

    callback_query_id: str
    text: str | None = Field(default=None, max_length=200)
    show_alert: bool | None = None
    url: str | None = None
    cache_time: int | None = Field(default=None, ge=0)
