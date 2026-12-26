"""Composable, async-friendly filters with &, |, ~ operators."""

from __future__ import annotations

import inspect
import re
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any

from splusx.runtime.fsm import FSMContext, State
from splusx.types.base import ChatType
from splusx.types.keyboards import CallbackQuery
from splusx.types.message import Message

Event = Message | CallbackQuery


class Filter(ABC):
    """Base filter supporting boolean composition via `&`, `|`, and `~`."""

    @abstractmethod
    async def check(self, event: Event, data: dict[str, Any]) -> bool: ...

    def __and__(self, other: Filter) -> Filter:
        return _AndFilter(self, other)

    def __or__(self, other: Filter) -> Filter:
        return _OrFilter(self, other)

    def __invert__(self) -> Filter:
        return _NotFilter(self)


class _AndFilter(Filter):
    def __init__(self, left: Filter, right: Filter) -> None:
        self.left = left
        self.right = right

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        return await self.left.check(event, data) and await self.right.check(event, data)


class _OrFilter(Filter):
    def __init__(self, left: Filter, right: Filter) -> None:
        self.left = left
        self.right = right

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        return await self.left.check(event, data) or await self.right.check(event, data)


class _NotFilter(Filter):
    def __init__(self, inner: Filter) -> None:
        self.inner = inner

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        return not await self.inner.check(event, data)


class Command(Filter):
    """Match `/command` messages. Pass no args to match any `/` command."""

    def __init__(self, *commands: str) -> None:
        self.commands = {c.lstrip("/").lower() for c in commands}

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        if not isinstance(event, Message) or not event.command:
            return False
        if not self.commands:
            return True
        return event.command in self.commands


class Text(Filter):
    """Match text messages by exact match, prefix, substring, or presence."""

    def __init__(
        self,
        equals: str | None = None,
        *,
        startswith: str | None = None,
        contains: str | None = None,
        ignore_case: bool = False,
    ) -> None:
        self.equals = equals
        self.startswith = startswith
        self.contains = contains
        self.ignore_case = ignore_case

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        if not isinstance(event, Message) or event.text is None:
            return False
        text = event.text.lower() if self.ignore_case else event.text
        if self.equals is not None:
            target = self.equals.lower() if self.ignore_case else self.equals
            if text != target:
                return False
        if self.startswith is not None:
            prefix = self.startswith.lower() if self.ignore_case else self.startswith
            if not text.startswith(prefix):
                return False
        if self.contains is not None:
            needle = self.contains.lower() if self.ignore_case else self.contains
            if needle not in text:
                return False
        return True


class Regex(Filter):
    """Match message text or callback data against a regular expression."""

    def __init__(self, pattern: str | re.Pattern[str], flags: int = 0) -> None:
        self.pattern = re.compile(pattern, flags) if isinstance(pattern, str) else pattern

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        target = event.text if isinstance(event, Message) else event.data
        if target is None:
            return False
        match = self.pattern.search(target)
        if match is not None:
            data["regex_match"] = match
            return True
        return False


class CallbackData(Filter):
    """Match incoming CallbackQuery.data by exact value, prefix, or regex."""

    def __init__(
        self,
        value: str | None = None,
        *,
        prefix: bool = False,
        regex: str | re.Pattern[str] | None = None,
    ) -> None:
        self.value = value
        self.prefix = prefix
        self.regex = re.compile(regex) if isinstance(regex, str) else regex

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        if not isinstance(event, CallbackQuery) or event.data is None:
            return False
        if self.value is not None:
            if self.prefix:
                if not event.data.startswith(self.value):
                    return False
            elif event.data != self.value:
                return False
        if self.regex is not None:
            match = self.regex.search(event.data)
            if match is None:
                return False
            data["callback_match"] = match
        return True


class ChatTypeFilter(Filter):
    """Match messages or callbacks originating from specific chat types."""

    def __init__(self, *chat_types: ChatType | str) -> None:
        self.chat_types = {str(ct) for ct in chat_types}

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        msg = event if isinstance(event, Message) else event.message
        if msg is None:
            return False
        return msg.chat.type in self.chat_types


class HasMedia(Filter):
    """Match messages containing any media or specific media fields (photo, video, document...)."""

    _MEDIA_FIELDS = (
        "photo",
        "audio",
        "document",
        "video",
        "animation",
        "voice",
        "video_note",
        "sticker",
        "contact",
        "location",
    )

    def __init__(self, *kinds: str) -> None:
        self.kinds = kinds or self._MEDIA_FIELDS

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        if not isinstance(event, Message):
            return False
        return any(getattr(event, kind, None) is not None for kind in self.kinds)


class StateFilter(Filter):
    """Match current FSM state: a specific State/str, '*' for any active state, or None for no state."""

    def __init__(self, *states: State | str | None) -> None:
        self.targets = {s.name if isinstance(s, State) else s for s in states}

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        state_ctx: FSMContext | None = data.get("state")
        current = await state_ctx.get_state() if state_ctx is not None else None
        if "*" in self.targets:
            return current is not None
        return current in self.targets


class CustomFilter(Filter):
    """Wrap any sync or async callable `(event) -> bool` as a composable Filter."""

    def __init__(self, predicate: Callable[[Event], bool | Awaitable[bool]]) -> None:
        self.predicate = predicate

    async def check(self, event: Event, data: dict[str, Any]) -> bool:
        res = self.predicate(event)
        if inspect.isawaitable(res):
            return bool(await res)
        return bool(res)
