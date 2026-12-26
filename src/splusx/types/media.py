"""Media, file, location, contact, sticker, and InputMedia models for Soroush Plus."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import ConfigDict, Field

from splusx.types.base import InputFile, ParseMode, SPlusModel
from splusx.types.message import MessageEntity

MediaInput = str | Path | bytes | InputFile


def normalize_media_input(value: MediaInput) -> str | InputFile:
    """Convert Path or bytes into InputFile while leaving file_id/URL strings untouched."""
    if isinstance(value, (str, InputFile)):
        return value
    if isinstance(value, Path):
        return InputFile(source=value)
    if isinstance(value, bytes):
        return InputFile(source=value)
    raise TypeError(f"Unsupported media input type: {type(value).__name__}")


class PhotoSize(SPlusModel):
    """Represents one size of a photo or a file/sticker thumbnail."""

    file_id: str
    file_unique_id: str
    width: int
    height: int
    file_size: int | None = None


class Animation(SPlusModel):
    """Represents an animation file (GIF or H.264/MPEG-4 AVC video without sound)."""

    file_id: str
    file_unique_id: str
    width: int
    height: int
    duration: int
    thumb: PhotoSize | None = None
    file_name: str | None = None
    mime_type: str | None = None
    file_size: int | None = None


class Audio(SPlusModel):
    """Represents an audio file treated as music by Soroush Plus clients."""

    file_id: str
    file_unique_id: str
    duration: int
    performer: str | None = None
    title: str | None = None
    file_name: str | None = None
    mime_type: str | None = None
    file_size: int | None = None
    thumb: PhotoSize | None = None


class Document(SPlusModel):
    """Represents a general file (as opposed to photos, voice messages, and audio files)."""

    file_id: str
    file_unique_id: str
    thumb: PhotoSize | None = None
    file_name: str | None = None
    mime_type: str | None = None
    file_size: int | None = None


class Video(SPlusModel):
    """Represents a video file."""

    file_id: str
    file_unique_id: str
    width: int
    height: int
    duration: int
    thumb: PhotoSize | None = None
    file_name: str | None = None
    mime_type: str | None = None
    file_size: int | None = None


class VideoNote(SPlusModel):
    """Represents a video message (round square MPEG4 up to 1 minute)."""

    file_id: str
    file_unique_id: str
    length: int
    duration: int
    thumb: PhotoSize | None = None
    file_size: int | None = None


class Voice(SPlusModel):
    """Represents a voice note."""

    file_id: str
    file_unique_id: str
    duration: int
    mime_type: str | None = None
    file_size: int | None = None


class Contact(SPlusModel):
    """Represents a phone contact."""

    phone_number: str
    first_name: str
    last_name: str | None = None
    user_id: int | None = None
    vcard: str | None = None


class Location(SPlusModel):
    """Represents a point on the map."""

    latitude: float
    longitude: float


class File(SPlusModel):
    """Represents a file ready to be downloaded via https://api.splus.ir/file/bot<token>/<file_path>."""

    file_id: str
    file_unique_id: str
    file_size: int | None = None
    file_path: str | None = None


class MaskPosition(SPlusModel):
    """Describes the position on faces where a mask should be placed by default."""

    point: str
    x_shift: float
    y_shift: float
    scale: float


class Sticker(SPlusModel):
    """Represents a sticker."""

    file_id: str
    file_unique_id: str
    width: int
    height: int
    is_animated: bool = False
    is_video: bool = False
    thumb: PhotoSize | None = None
    emoji: str | None = None
    set_name: str | None = None
    mask_position: MaskPosition | None = None
    file_size: int | None = None


class StickerSet(SPlusModel):
    """Represents a sticker set."""

    name: str
    title: str
    stickers: list[Sticker]
    thumb: PhotoSize | None = None


# ── InputMedia Objects (for sendMediaGroup & editMessageMedia) ────────


class _BaseInputMedia(SPlusModel):
    model_config = ConfigDict(
        extra="allow",
        populate_by_name=True,
        frozen=True,
        arbitrary_types_allowed=True,
    )

    media: str | InputFile
    caption: str | None = Field(default=None, max_length=1024)
    parse_mode: ParseMode | str | None = None
    caption_entities: list[MessageEntity] | None = None


class InputMediaPhoto(_BaseInputMedia):
    type: Literal["photo"] = "photo"


class InputMediaVideo(_BaseInputMedia):
    type: Literal["video"] = "video"
    width: int | None = None
    height: int | None = None
    duration: int | None = None
    supports_streaming: bool | None = None


class InputMediaAnimation(_BaseInputMedia):
    type: Literal["animation"] = "animation"
    width: int | None = None
    height: int | None = None
    duration: int | None = None


class InputMediaAudio(_BaseInputMedia):
    type: Literal["audio"] = "audio"
    duration: int | None = None
    performer: str | None = None
    title: str | None = None


class InputMediaDocument(_BaseInputMedia):
    type: Literal["document"] = "document"
    disable_content_type_detection: bool | None = None


InputMedia = (
    InputMediaPhoto
    | InputMediaVideo
    | InputMediaAnimation
    | InputMediaAudio
    | InputMediaDocument
)
