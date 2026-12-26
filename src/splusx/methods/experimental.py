"""Experimental methods documented as 'coming soon' (به‌زودی) in Soroush Plus docs.

Ready to use as soon as Soroush Plus activates them on api.splus.ir.
"""

from __future__ import annotations

from enum import StrEnum
from typing import ClassVar

from pydantic import Field

from splusx.methods.base import BaseMethod
from splusx.types.base import ChatId, SPlusModel
from splusx.types.media import PhotoSize, StickerSet
from splusx.types.user import Chat


class ChatAction(StrEnum):
    TYPING = "typing"
    UPLOAD_PHOTO = "upload_photo"
    RECORD_VIDEO = "record_video"
    UPLOAD_VIDEO = "upload_video"
    RECORD_VOICE = "record_voice"
    UPLOAD_VOICE = "upload_voice"
    UPLOAD_DOCUMENT = "upload_document"
    CHOOSE_STICKER = "choose_sticker"
    FIND_LOCATION = "find_location"
    RECORD_VIDEO_NOTE = "record_video_note"
    UPLOAD_VIDEO_NOTE = "upload_video_note"


class ForceReply(SPlusModel):
    """Display a reply interface to the user (marked 'coming soon' in docs)."""

    force_reply: bool = True
    input_field_placeholder: str | None = Field(default=None, min_length=1, max_length=64)
    selective: bool | None = None


class UserProfilePhotos(SPlusModel):
    """Represents a user's profile pictures (marked 'coming soon' in docs)."""

    total_count: int
    photos: list[list[PhotoSize]]


class SendChatAction(BaseMethod[bool]):
    """Broadcast a bot status action (typing, upload_photo, etc.). Marked 'coming soon'."""

    __api_method__: ClassVar[str] = "sendChatAction"
    __response_type__: ClassVar[type[bool]] = bool

    chat_id: ChatId
    action: ChatAction | str


class GetUserProfilePhotos(BaseMethod[UserProfilePhotos]):
    """Get a list of profile pictures for a user. Marked 'coming soon'."""

    __api_method__: ClassVar[str] = "getUserProfilePhotos"
    __response_type__: ClassVar[type[UserProfilePhotos]] = UserProfilePhotos

    user_id: int
    offset: int | None = None
    limit: int | None = Field(default=None, ge=1, le=100)


class PinChatMessage(BaseMethod[bool]):
    """Pin a message in a chat. Marked 'coming soon'."""

    __api_method__: ClassVar[str] = "pinChatMessage"
    __response_type__: ClassVar[type[bool]] = bool

    chat_id: ChatId
    message_id: int


class UnpinChatMessage(BaseMethod[bool]):
    """Unpin a message in a chat. Marked 'coming soon'."""

    __api_method__: ClassVar[str] = "unpinChatMessage"
    __response_type__: ClassVar[type[bool]] = bool

    chat_id: ChatId
    message_id: int | None = None


class GetChat(BaseMethod[Chat]):
    """Get up-to-date information about a chat. Marked 'coming soon'."""

    __api_method__: ClassVar[str] = "getChat"
    __response_type__: ClassVar[type[Chat]] = Chat

    chat_id: ChatId


class GetStickerSet(BaseMethod[StickerSet]):
    """Get a sticker set by name. Marked 'coming soon'."""

    __api_method__: ClassVar[str] = "getStickerSet"
    __response_type__: ClassVar[type[StickerSet]] = StickerSet

    name: str
