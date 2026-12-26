"""Keyboard markup models, ergonomic builders, and CallbackQuery for Soroush Plus."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import Field, field_validator

from splusx.types.base import SPlusModel
from splusx.types.user import User

if TYPE_CHECKING:
    from splusx.types.message import Message


class InlineKeyboardButton(SPlusModel):
    """Represents one button of an inline keyboard."""

    text: str = Field(min_length=1)
    url: str | None = None
    callback_data: str | None = None

    @field_validator("callback_data")
    @classmethod
    def _validate_callback_data(cls, value: str | None) -> str | None:
        if value is not None:
            size = len(value.encode("utf-8"))
            if not (1 <= size <= 64):
                raise ValueError(f"callback_data must be 1..64 UTF-8 bytes, got {size}")
        return value


class InlineKeyboardMarkup(SPlusModel):
    """Represents an inline keyboard attached directly to a message."""

    inline_keyboard: list[list[InlineKeyboardButton]]


class KeyboardButton(SPlusModel):
    """Represents one button of a custom reply keyboard."""

    text: str = Field(min_length=1)
    request_contact: bool | None = None
    request_location: bool | None = None


class ReplyKeyboardMarkup(SPlusModel):
    """Represents a custom keyboard with reply options (accepts KeyboardButton or plain str)."""

    keyboard: list[list[KeyboardButton]]
    resize_keyboard: bool | None = None
    one_time_keyboard: bool | None = None
    input_field_placeholder: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("keyboard", mode="before")
    @classmethod
    def _coerce_str_buttons(cls, value: object) -> object:
        if isinstance(value, list):
            return [
                [KeyboardButton(text=btn) if isinstance(btn, str) else btn for btn in row]
                if isinstance(row, list)
                else row
                for row in value
            ]
        return value


class ReplyKeyboardRemove(SPlusModel):
    """Requests Soroush Plus clients to remove the current custom keyboard."""

    remove_keyboard: bool = True


ReplyMarkup = InlineKeyboardMarkup | ReplyKeyboardMarkup | ReplyKeyboardRemove


class CallbackQuery(SPlusModel):
    """Represents an incoming callback query from an inline keyboard button."""

    id: str
    from_user: User = Field(alias="from")
    message: Message | None = None
    data: str | None = None


# ── Ergonomic Builders ────────────────────────────────────────────────


class InlineKeyboardBuilder:
    """Fluent builder for constructing InlineKeyboardMarkup cleanly."""

    def __init__(self) -> None:
        self._rows: list[list[InlineKeyboardButton]] = [[]]

    def button(
        self,
        text: str,
        *,
        callback_data: str | None = None,
        url: str | None = None,
    ) -> Self:
        self._rows[-1].append(
            InlineKeyboardButton(text=text, callback_data=callback_data, url=url)
        )
        return self

    def row(self, *buttons: InlineKeyboardButton) -> Self:
        if buttons:
            if self._rows[-1]:
                self._rows.append(list(buttons))
            else:
                self._rows[-1] = list(buttons)
            self._rows.append([])
        elif self._rows[-1]:
            self._rows.append([])
        return self

    def adjust(self, *sizes: int) -> Self:
        """Reflow all buttons into rows of the given widths (repeating last width)."""
        if not sizes or any(s < 1 for s in sizes):
            raise ValueError("Row sizes must be positive integers")
        flat = [btn for r in self._rows for btn in r]
        new_rows: list[list[InlineKeyboardButton]] = []
        idx = 0
        size_idx = 0
        while idx < len(flat):
            width = sizes[min(size_idx, len(sizes) - 1)]
            new_rows.append(flat[idx : idx + width])
            idx += width
            size_idx += 1
        self._rows = new_rows or [[]]
        return self

    def as_markup(self) -> InlineKeyboardMarkup:
        rows = [r for r in self._rows if r]
        return InlineKeyboardMarkup(inline_keyboard=rows)


class ReplyKeyboardBuilder:
    """Fluent builder for constructing ReplyKeyboardMarkup cleanly."""

    def __init__(self) -> None:
        self._rows: list[list[KeyboardButton]] = [[]]

    def button(
        self,
        text: str,
        *,
        request_contact: bool | None = None,
        request_location: bool | None = None,
    ) -> Self:
        self._rows[-1].append(
            KeyboardButton(
                text=text,
                request_contact=request_contact,
                request_location=request_location,
            )
        )
        return self

    def row(self, *buttons: KeyboardButton) -> Self:
        if buttons:
            if self._rows[-1]:
                self._rows.append(list(buttons))
            else:
                self._rows[-1] = list(buttons)
            self._rows.append([])
        elif self._rows[-1]:
            self._rows.append([])
        return self

    def adjust(self, *sizes: int) -> Self:
        if not sizes or any(s < 1 for s in sizes):
            raise ValueError("Row sizes must be positive integers")
        flat = [btn for r in self._rows for btn in r]
        new_rows: list[list[KeyboardButton]] = []
        idx = 0
        size_idx = 0
        while idx < len(flat):
            width = sizes[min(size_idx, len(sizes) - 1)]
            new_rows.append(flat[idx : idx + width])
            idx += width
            size_idx += 1
        self._rows = new_rows or [[]]
        return self

    def as_markup(
        self,
        *,
        resize_keyboard: bool | None = True,
        one_time_keyboard: bool | None = None,
        input_field_placeholder: str | None = None,
    ) -> ReplyKeyboardMarkup:
        rows = [r for r in self._rows if r]
        return ReplyKeyboardMarkup(
            keyboard=rows,
            resize_keyboard=resize_keyboard,
            one_time_keyboard=one_time_keyboard,
            input_field_placeholder=input_field_placeholder,
        )
