"""Media, file, location, contact, and sticker methods."""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import Field

from splusx.methods.base import BaseMethod
from splusx.types.base import ChatId, InputFile, ParseMode
from splusx.types.keyboards import ReplyMarkup
from splusx.types.media import File, InputMedia
from splusx.types.message import Message, MessageEntity


class SendPhoto(BaseMethod[Message]):
    """Send a photo (up to 10 MB when uploaded)."""

    __api_method__: ClassVar[str] = "sendPhoto"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    photo: str | InputFile
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendDocument(BaseMethod[Message]):
    """Send a general file (up to 50 MB when uploaded)."""

    __api_method__: ClassVar[str] = "sendDocument"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    document: str | InputFile
    thumb: InputFile | None = None
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None
    disable_content_type_detection: bool | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendVideo(BaseMethod[Message]):
    """Send an MPEG4 video (up to 50 MB when uploaded)."""

    __api_method__: ClassVar[str] = "sendVideo"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    video: str | InputFile
    duration: int | None = None
    width: int | None = None
    height: int | None = None
    thumb: InputFile | None = None
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None
    supports_streaming: bool | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendAudio(BaseMethod[Message]):
    """Send an MP3/M4A audio file (up to 50 MB when uploaded)."""

    __api_method__: ClassVar[str] = "sendAudio"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    audio: str | InputFile
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None
    duration: int | None = None
    performer: str | None = None
    title: str | None = None
    thumb: InputFile | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendAnimation(BaseMethod[Message]):
    """Send a GIF or H.264/MPEG-4 AVC silent animation (up to 50 MB)."""

    __api_method__: ClassVar[str] = "sendAnimation"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    animation: str | InputFile
    duration: int | None = None
    width: int | None = None
    height: int | None = None
    thumb: InputFile | None = None
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendVoice(BaseMethod[Message]):
    """Send a voice message (OGG/OPUS, MP3, or M4A up to 50 MB)."""

    __api_method__: ClassVar[str] = "sendVoice"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    voice: str | InputFile
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None
    duration: int | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendVideoNote(BaseMethod[Message]):
    """Send a round square video message (up to 1 minute)."""

    __api_method__: ClassVar[str] = "sendVideoNote"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    video_note: str | InputFile
    duration: int | None = None
    length: int | None = None
    thumb: InputFile | None = None
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendMediaGroup(BaseMethod[list[Message]]):
    """Send a group of 2 to 10 photos, videos, documents, or audios as an album."""

    __api_method__: ClassVar[str] = "sendMediaGroup"
    __response_type__: ClassVar[Any] = list[Message]

    chat_id: ChatId
    media: list[InputMedia] = Field(min_length=2, max_length=10)


class SendLocation(BaseMethod[Message]):
    """Send a point on the map."""

    __api_method__: ClassVar[str] = "sendLocation"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    latitude: float
    longitude: float
    horizontal_accuracy: float | None = Field(default=None, ge=0.0, le=1500.0)
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendContact(BaseMethod[Message]):
    """Send a phone contact."""

    __api_method__: ClassVar[str] = "sendContact"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    phone_number: str
    first_name: str
    last_name: str | None = None
    vcard: str | None = Field(default=None, max_length=2048)
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class SendSticker(BaseMethod[Message]):
    """Send a static (.WEBP), animated (.TGS), or video (.WEBM) sticker."""

    __api_method__: ClassVar[str] = "sendSticker"
    __response_type__: ClassVar[type[Message]] = Message

    chat_id: ChatId
    sticker: str | InputFile
    reply_markup: ReplyMarkup | dict[str, Any] | None = None


class GetFile(BaseMethod[File]):
    """Get basic info about a file and prepare it for downloading (up to 20 MB)."""

    __api_method__: ClassVar[str] = "getFile"
    __response_type__: ClassVar[type[File]] = File

    file_id: str
