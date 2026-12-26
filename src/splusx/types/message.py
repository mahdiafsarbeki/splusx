"""Message and MessageEntity models for Soroush Plus."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import Field

from splusx.types.base import SPlusModel
from splusx.types.user import Chat, User

if TYPE_CHECKING:
    from splusx.types.keyboards import InlineKeyboardMarkup
    from splusx.types.media import (
        Animation,
        Audio,
        Contact,
        Document,
        Location,
        PhotoSize,
        Sticker,
        Video,
        VideoNote,
        Voice,
    )


class MessageId(SPlusModel):
    """Represents a unique message identifier."""

    message_id: int


class MessageEntity(SPlusModel):
    """Represents a special entity in a text message (mention, URL, bold, etc.)."""

    type: str
    offset: int
    length: int
    url: str | None = None
    user: User | None = None
    language: str | None = None


class Message(SPlusModel):
    """Represents a Soroush Plus message.

    Note: Per Soroush Plus docs, message_id may be 0 for server-scheduled/ephemeral messages.
    Always check `message.message_id is not None` instead of truthiness.
    """

    message_id: int
    date: int
    chat: Chat
    from_user: User | None = Field(default=None, alias="from")

    forward_from: User | None = None
    forward_from_chat: Chat | None = None
    forward_from_message_id: int | None = None
    forward_signature: str | None = None
    forward_sender_name: str | None = None
    forward_date: int | None = None

    reply_to_message: Message | None = None
    via_bot: User | None = None
    edit_date: int | None = None
    has_protected_content: bool | None = None
    media_group_id: str | None = None

    text: str | None = None
    entities: list[MessageEntity] | None = None
    caption: str | None = None
    caption_entities: list[MessageEntity] | None = None

    photo: list[PhotoSize] | None = None
    audio: Audio | None = None
    document: Document | None = None
    video: Video | None = None
    animation: Animation | None = None
    voice: Voice | None = None
    video_note: VideoNote | None = None
    sticker: Sticker | None = None
    contact: Contact | None = None
    location: Location | None = None

    new_chat_title: str | None = None
    new_chat_photo: list[PhotoSize] | None = None
    pinned_message: Message | None = None
    reply_markup: InlineKeyboardMarkup | None = None

    @property
    def is_command(self) -> bool:
        """True if the message starts with a '/' command."""
        return bool(self.text and self.text.startswith("/"))

    @property
    def command(self) -> str | None:
        """Extract normalized command name without leading '/' or '@bot' suffix."""
        if not self.is_command or not self.text:
            return None
        token = self.text.split(maxsplit=1)[0][1:]
        return token.split("@", maxsplit=1)[0].lower() or None

    @property
    def command_args(self) -> str:
        """Return everything after the command token, or empty string."""
        if not self.is_command or not self.text:
            return ""
        parts = self.text.split(maxsplit=1)
        return parts[1].strip() if len(parts) > 1 else ""
