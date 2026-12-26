"""Base Pydantic model, enums, and common input types."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, BinaryIO

from pydantic import BaseModel, ConfigDict

ChatId = int | str


class SPlusModel(BaseModel):
    """Base model for all Soroush Plus API objects.

    - frozen=True: prevents accidental mutation of incoming updates.
    - extra="allow": guarantees forward-compatibility when Soroush Plus adds new fields.
    - populate_by_name=True: allows both Pythonic names (from_user) and JSON aliases (from).
    """

    model_config = ConfigDict(
        extra="allow",
        populate_by_name=True,
        frozen=True,
    )

    @property
    def raw_extra(self) -> dict[str, Any]:
        """Any undocumented or newly-added fields returned by the server."""
        return dict(self.model_extra or {})


class ParseMode(StrEnum):
    """Supported text formatting modes in Soroush Plus."""

    MARKDOWN_V2 = "MarkdownV2"
    HTML = "HTML"
    MARKDOWN = "Markdown"


class ChatType(StrEnum):
    """Supported chat types in Soroush Plus."""

    PRIVATE = "private"
    GROUP = "group"
    CHANNEL = "channel"


class EntityType(StrEnum):
    """Message entity types documented by Soroush Plus."""

    MENTION = "mention"
    HASHTAG = "hashtag"
    CASHTAG = "cashtag"
    BOT_COMMAND = "bot_command"
    URL = "url"
    EMAIL = "email"
    PHONE_NUMBER = "phone_number"
    BOLD = "bold"
    ITALIC = "italic"
    UNDERLINE = "underline"
    STRIKETHROUGH = "strikethrough"
    SPOILER = "spoiler"
    CODE = "code"
    PRE = "pre"
    TEXT_LINK = "text_link"
    TEXT_MENTION = "text_mention"
    BLOCKQUOTE = "blockquote"
    EXPANDABLE_BLOCKQUOTE = "expandable_blockquote"


class ResponseParameters(SPlusModel):
    """Additional metadata returned on API errors (e.g., rate limits)."""

    retry_after: int | None = None


@dataclass(frozen=True, slots=True)
class InputFile:
    """Wrapper for uploading binary files via multipart/form-data."""

    source: Path | bytes | BinaryIO
    filename: str | None = None
    content_type: str | None = None

    def read_payload(self) -> tuple[str, bytes, str | None]:
        """Return (filename, content_bytes, content_type) ready for upload."""
        if isinstance(self.source, Path):
            name = self.filename or self.source.name
            return name, self.source.read_bytes(), self.content_type
        if isinstance(self.source, bytes):
            name = self.filename or "file.bin"
            return name, self.source, self.content_type
        data = self.source.read()
        if not isinstance(data, bytes):
            raise TypeError("InputFile stream must be opened in binary mode ('rb')")
        stream_name = getattr(self.source, "name", None)
        fallback = Path(stream_name).name if isinstance(stream_name, str) else "file.bin"
        return self.filename or fallback, data, self.content_type
