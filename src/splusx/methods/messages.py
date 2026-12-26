"""Messaging, forwarding, copying, editing, and deletion methods."""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import Field

from splusx.methods.base import BaseMethod
from splusx.types.base import ChatId, ParseMode
from splusx.types.keyboards import InlineKeyboardMarkup, ReplyMarkup
from splusx.types.media import InputMedia
from splusx.types.message import Message, MessageEntity, MessageId


class SendMessage(BaseMethod[Message]):
    """Send a text message to a chat."""

    __api_method__: ClassVar[str] = "sendMessage"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    text: str = Field(min_length=1, max_length=4096)
    parse_mode: ParseMode | str | None = None
    entities: list[MessageEntity] | None = None
    disable_web_page_preview: bool | None = None
    reply_to_message_id: int | None = None
    allow_sending_without_reply: bool | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class ForwardMessage(BaseMethod[Message]):
    """Forward a message of any kind."""

    __api_method__: ClassVar[str] = "forwardMessage"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    from_chat_id: ChatId
    message_id: int


class CopyMessage(BaseMethod[MessageId]):
    """Copy a message without a forward link to the original message."""

    __api_method__: ClassVar[str] = "copyMessage"
    __response_type__: ClassVar[type[MessageId]] = MessageId

    chat_id: ChatId
    from_chat_id: ChatId
    message_id: int
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class EditMessageText(BaseMethod[Message | bool]):
    """Edit text of an existing message."""

    __api_method__: ClassVar[str] = "editMessageText"
    __response_type__: ClassVar[Any] = Message | bool

    chat_id: ChatId
    message_id: int
    text: str = Field(min_length=1, max_length=4096)
    parse_mode: ParseMode | str | None = None
    entities: list[MessageEntity] | None = None
    disable_web_page_preview: bool | None = None
    reply_markup: InlineKeyboardMarkup | dict[str, Any] | None = None


class EditMessageCaption(BaseMethod[Message | bool]):
    """Edit caption of an existing media message."""

    __api_method__: ClassVar[str] = "editMessageCaption"
    __response_type__: ClassVar[Any] = Message | bool

    chat_id: ChatId
    message_id: int
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None
    reply_markup: InlineKeyboardMarkup | dict[str, Any] | None = None


class EditMessageMedia(BaseMethod[Message | bool]):
    """Edit animation, audio, document, photo, or video media of a message."""

    __api_method__: ClassVar[str] = "editMessageMedia"
    __response_type__: ClassVar[Any] = Message | bool

    chat_id: ChatId
    message_id: int
    media: InputMedia
    reply_markup: InlineKeyboardMarkup | dict[str, Any] | None = None


class EditMessageReplyMarkup(BaseMethod[Message | bool]):
    """Edit only the inline keyboard markup of a message."""

    __api_method__: ClassVar[str] = "editMessageReplyMarkup"
    __response_type__: ClassVar[Any] = Message | bool

    chat_id: ChatId
    message_id: int
    reply_markup: InlineKeyboardMarkup | dict[str, Any] | None = None


class DeleteMessage(BaseMethod[bool]):
    """Delete a message (must be sent less than 48 hours ago)."""

    __api_method__: ClassVar[str] = "deleteMessage"
    __response_type__: ClassVar[type[bool]] = bool

    chat_id: ChatId
    message_id: int
