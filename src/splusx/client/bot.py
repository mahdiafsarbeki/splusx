"""Ergonomic, production-ready async client for Soroush Plus Bot API."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, Self, TypeVar

from splusx.client.file_cache import BaseFileCache, compute_media_fingerprint
from splusx.config import SPlusConfig
from splusx.exceptions import (
    SPlusConfigError,
    SPlusError,
    SPlusRateLimitError,
    SPlusUnauthorizedError,
)
from splusx.logging import classify_error, get_logger, set_debug, set_update_logs
from splusx.methods.base import BaseMethod
from splusx.methods.bot import (
    Close,
    DeleteMyCommands,
    GetMe,
    GetMyCommands,
    LogOut,
    SetMyCommands,
)
from splusx.methods.callbacks import AnswerCallbackQuery
from splusx.methods.media import (
    GetFile,
    SendAnimation,
    SendAudio,
    SendContact,
    SendDocument,
    SendLocation,
    SendMediaGroup,
    SendPhoto,
    SendSticker,
    SendVideo,
    SendVideoNote,
    SendVoice,
)
from splusx.methods.messages import (
    CopyMessage,
    DeleteMessage,
    EditMessageCaption,
    EditMessageMedia,
    EditMessageReplyMarkup,
    EditMessageText,
    ForwardMessage,
    SendMessage,
)
from splusx.methods.updates import (
    DeleteWebhook,
    GetUpdates,
    GetWebhookInfo,
    SetWebhook,
)
from splusx.transport.aiohttp import AiohttpSession
from splusx.transport.base import BaseSession
from splusx.transport.ratelimit import RateLimiter
from splusx.types.base import ChatId, InputFile, ParseMode
from splusx.types.commands import BotCommand, BotCommandScope, WebhookInfo
from splusx.types.keyboards import CallbackQuery, InlineKeyboardMarkup, ReplyMarkup
from splusx.types.media import File, InputMedia, MediaInput, normalize_media_input
from splusx.types.message import Message, MessageEntity, MessageId
from splusx.types.update import Update
from splusx.types.user import User

T = TypeVar("T")

logger = get_logger("client")
poll_logger = get_logger("polling")


def _extract_file_id(kind: str, msg: Message) -> str | None:
    if kind == "photo" and msg.photo:
        return msg.photo[-1].file_id
    media_obj = getattr(msg, kind, None)
    return getattr(media_obj, "file_id", None) if media_obj is not None else None


class SPlusBot:
    """High-level async client for Soroush Plus bots with optional RateLimiter and file_id cache."""

    def __init__(
        self,
        token: str,
        *,
        config: SPlusConfig | None = None,
        session: BaseSession | None = None,
        default_parse_mode: ParseMode | str | None = None,
        rate_limiter: RateLimiter | None = None,
        file_cache: BaseFileCache | None = None,
        debug: bool | None = None,
        log_updates: bool | None = None,
        banner: bool = True,
    ) -> None:
        clean_token = token.strip()
        if not clean_token or ":" not in clean_token:
            raise SPlusConfigError(
                "Invalid bot token format. Expected '<bot_id>:<secret>' from @botfather."
            )
        self._token = clean_token
        self.config = config or SPlusConfig()
        self.session: BaseSession = session or AiohttpSession(self.config)
        self._owns_session = session is None
        self.default_parse_mode = default_parse_mode
        self.rate_limiter = rate_limiter
        self.file_cache = file_cache
        self.banner = banner
        if debug is not None:
            self.set_debug(debug)
        if log_updates is not None:
            self.set_update_logs(log_updates)

    def set_debug(self, enabled: bool) -> None:
        """Enable or disable verbose DEBUG logs (off by default)."""
        set_debug(enabled)

    def set_update_logs(self, enabled: bool) -> None:
        """Enable or disable per-update INFO logs (off by default)."""
        set_update_logs(enabled)

    @property
    def bot_id(self) -> int | None:
        prefix = self._token.split(":", maxsplit=1)[0]
        return int(prefix) if prefix.isdigit() else None

    async def __call__(self, method: BaseMethod[T]) -> T:
        """Execute any typed BaseMethod directly, honoring RateLimiter if configured."""
        if self.rate_limiter is not None and method.__api_method__ != "getUpdates":
            chat_id = getattr(method, "chat_id", None)
            await self.rate_limiter.acquire(chat_id=chat_id)
        return await self.session.make_request(self._token, method)

    async def close(self) -> None:
        if self._owns_session:
            await self.session.close()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        await self.close()

    def _resolve_parse_mode(
        self,
        parse_mode: ParseMode | str | None,
        entities: list[MessageEntity] | None,
    ) -> ParseMode | str | None:
        if entities is not None:
            return None
        return parse_mode if parse_mode is not None else self.default_parse_mode

    @staticmethod
    def _coerce_thumb(thumb: Path | bytes | InputFile | None) -> InputFile | None:
        if thumb is None or isinstance(thumb, InputFile):
            return thumb
        return InputFile(source=thumb)

    async def _resolve_cached_media(
        self,
        kind: str,
        media: MediaInput,
    ) -> tuple[str | InputFile, str | None]:
        """Check file_cache before uploading binary media; returns (resolved_media, cache_key)."""
        normalized = normalize_media_input(media)
        if self.file_cache is None or isinstance(normalized, str):
            return normalized, None
        fingerprint = compute_media_fingerprint(kind, normalized)
        if fingerprint is None:
            return normalized, None
        cached_id = await self.file_cache.get(fingerprint)
        if cached_id is not None:
            logger.debug("Cache hit for %s (file_id reused)", kind)
            return cached_id, None
        return normalized, fingerprint

    async def _store_cached_media(self, kind: str, cache_key: str | None, msg: Message) -> None:
        if self.file_cache is not None and cache_key is not None:
            file_id = _extract_file_id(kind, msg)
            if file_id:
                await self.file_cache.set(cache_key, file_id)

    # ── Identity, Lifecycle & Commands ────────────────────────────────

    async def get_me(self) -> User:
        return await self(GetMe())

    async def log_out(self) -> bool:
        return await self(LogOut())

    async def close_bot(self) -> bool:
        return await self(Close())

    async def set_my_commands(
        self,
        commands: list[BotCommand],
        *,
        scope: BotCommandScope | None = None,
        language_code: str | None = None,
    ) -> bool:
        return await self(SetMyCommands(commands=commands, scope=scope, language_code=language_code))

    async def delete_my_commands(
        self,
        *,
        scope: BotCommandScope | None = None,
        language_code: str | None = None,
    ) -> bool:
        return await self(DeleteMyCommands(scope=scope, language_code=language_code))

    async def get_my_commands(
        self,
        *,
        scope: BotCommandScope | None = None,
        language_code: str | None = None,
    ) -> list[BotCommand]:
        return await self(GetMyCommands(scope=scope, language_code=language_code))

    # ── Updates & Webhooks ────────────────────────────────────────────

    async def get_updates(
        self,
        *,
        offset: int | None = None,
        limit: int | None = None,
        timeout: int | None = None,
        allowed_updates: list[str] | None = None,
    ) -> list[Update]:
        return await self(
            GetUpdates(
                offset=offset,
                limit=limit,
                timeout=timeout,
                allowed_updates=allowed_updates,
            )
        )

    async def set_webhook(
        self,
        url: str,
        *,
        certificate: Path | bytes | InputFile | None = None,
        ip_address: str | None = None,
        max_connections: int | None = None,
        allowed_updates: list[str] | None = None,
        drop_pending_updates: bool | None = None,
    ) -> bool:
        return await self(
            SetWebhook(
                url=url,
                certificate=self._coerce_thumb(certificate),
                ip_address=ip_address,
                max_connections=max_connections,
                allowed_updates=allowed_updates,
                drop_pending_updates=drop_pending_updates,
            )
        )

    async def delete_webhook(self, *, drop_pending_updates: bool | None = None) -> bool:
        return await self(DeleteWebhook(drop_pending_updates=drop_pending_updates))

    async def get_webhook_info(self) -> WebhookInfo:
        return await self(GetWebhookInfo())

    async def poll(
        self,
        *,
        timeout: int = 30,
        limit: int = 100,
        allowed_updates: list[str] | None = None,
        initial_offset: int | None = None,
        error_sleep: float = 2.0,
    ) -> AsyncIterator[Update]:
        offset = initial_offset
        was_offline = False
        consecutive_errors = 0
        retry_delay = min(error_sleep, 1.0)
        poll_logger.debug("Polling active (timeout=%ds)", timeout)

        try:
            while True:
                try:
                    updates = await self.get_updates(
                        offset=offset,
                        limit=limit,
                        timeout=0 if consecutive_errors > 0 else timeout,
                        allowed_updates=allowed_updates,
                    )
                except asyncio.CancelledError:
                    raise
                except (SPlusUnauthorizedError, SPlusConfigError) as exc:
                    kind, _, clean_msg = classify_error(exc, method="getUpdates")
                    poll_logger.error("[%s] %s", kind, clean_msg, extra={"error_kind": kind})
                    raise
                except SPlusRateLimitError as exc:
                    wait_s = float(exc.retry_after) if exc.retry_after is not None else error_sleep
                    kind, _, clean_msg = classify_error(exc, method="getUpdates")
                    poll_logger.warning("[%s] %s", kind, clean_msg, extra={"error_kind": kind, "retry_after": int(wait_s)})
                    await asyncio.sleep(wait_s)
                    continue
                except SPlusError as exc:
                    consecutive_errors += 1
                    kind, _, clean_msg = classify_error(exc, method="getUpdates")
                    if consecutive_errors == 1 and not was_offline:
                        # Single transient idle socket / keep-alive drop: silently probe once
                        poll_logger.debug("Transient poll drop (%s), retrying...", kind)
                        await asyncio.sleep(0.3)
                        continue
                    if not was_offline:
                        was_offline = True
                        retry_delay = min(error_sleep, 1.0)
                        poll_logger.warning(
                            "[%s] %s - reconnecting...",
                            kind,
                            clean_msg,
                            extra={"error_kind": kind},
                        )
                    else:
                        retry_delay = min(retry_delay * 1.5, 5.0)
                        poll_logger.debug("Still offline (%s), retrying in %.1fs", kind, retry_delay)
                    await asyncio.sleep(retry_delay)
                    continue

                consecutive_errors = 0
                if was_offline:
                    was_offline = False
                    poll_logger.info("Reconnected")

                for update in updates:
                    offset = update.update_id + 1
                    poll_logger.debug(
                        "Update #%d [%s]",
                        update.update_id,
                        update.event_type,
                        extra={"update_id": update.update_id},
                    )
                    yield update
        except asyncio.CancelledError:
            poll_logger.debug("Polling stopped cleanly")
            raise

    # ── Text Messaging, Forwarding, Editing & Deletion ────────────────

    async def send_message(
        self,
        chat_id: ChatId,
        text: str,
        *,
        parse_mode: ParseMode | str | None = None,
        entities: list[MessageEntity] | None = None,
        disable_web_page_preview: bool | None = None,
        reply_to_message_id: int | None = None,
        allow_sending_without_reply: bool | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        return await self(
            SendMessage(
                chat_id=chat_id,
                text=text,
                parse_mode=self._resolve_parse_mode(parse_mode, entities),
                entities=entities,
                disable_web_page_preview=disable_web_page_preview,
                reply_to_message_id=reply_to_message_id,
                allow_sending_without_reply=allow_sending_without_reply,
                reply_markup=reply_markup,
            )
        )

    async def reply(
        self,
        message: Message,
        text: str,
        *,
        parse_mode: ParseMode | str | None = None,
        disable_web_page_preview: bool | None = None,
        allow_sending_without_reply: bool = True,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        return await self.send_message(
            chat_id=message.chat.id,
            text=text,
            parse_mode=parse_mode,
            disable_web_page_preview=disable_web_page_preview,
            reply_to_message_id=message.message_id,
            allow_sending_without_reply=allow_sending_without_reply,
            reply_markup=reply_markup,
        )

    async def forward_message(
        self,
        chat_id: ChatId,
        from_chat_id: ChatId,
        message_id: int,
    ) -> Message:
        return await self(
            ForwardMessage(chat_id=chat_id, from_chat_id=from_chat_id, message_id=message_id)
        )

    async def copy_message(
        self,
        chat_id: ChatId,
        from_chat_id: ChatId,
        message_id: int,
        *,
        caption: str | None = None,
        parse_mode: ParseMode | str | None = None,
        caption_entities: list[MessageEntity] | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> MessageId:
        return await self(
            CopyMessage(
                chat_id=chat_id,
                from_chat_id=from_chat_id,
                message_id=message_id,
                caption=caption,
                parse_mode=self._resolve_parse_mode(parse_mode, caption_entities),
                caption_entities=caption_entities,
                reply_markup=reply_markup,
            )
        )

    async def edit_message_text(
        self,
        chat_id: ChatId,
        message_id: int,
        text: str,
        *,
        parse_mode: ParseMode | str | None = None,
        entities: list[MessageEntity] | None = None,
        disable_web_page_preview: bool | None = None,
        reply_markup: InlineKeyboardMarkup | dict[str, Any] | None = None,
    ) -> Message | bool:
        return await self(
            EditMessageText(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                parse_mode=self._resolve_parse_mode(parse_mode, entities),
                entities=entities,
                disable_web_page_preview=disable_web_page_preview,
                reply_markup=reply_markup,
            )
        )

    async def edit_message_caption(
        self,
        chat_id: ChatId,
        message_id: int,
        caption: str | None = None,
        *,
        parse_mode: ParseMode | str | None = None,
        caption_entities: list[MessageEntity] | None = None,
        reply_markup: InlineKeyboardMarkup | dict[str, Any] | None = None,
    ) -> Message | bool:
        return await self(
            EditMessageCaption(
                chat_id=chat_id,
                message_id=message_id,
                caption=caption,
                parse_mode=self._resolve_parse_mode(parse_mode, caption_entities),
                caption_entities=caption_entities,
                reply_markup=reply_markup,
            )
        )

    async def edit_message_media(
        self,
        chat_id: ChatId,
        message_id: int,
        media: InputMedia,
        *,
        reply_markup: InlineKeyboardMarkup | dict[str, Any] | None = None,
    ) -> Message | bool:
        return await self(
            EditMessageMedia(
                chat_id=chat_id,
                message_id=message_id,
                media=media,
                reply_markup=reply_markup,
            )
        )

    async def edit_message_reply_markup(
        self,
        chat_id: ChatId,
        message_id: int,
        reply_markup: InlineKeyboardMarkup | dict[str, Any] | None = None,
    ) -> Message | bool:
        return await self(
            EditMessageReplyMarkup(
                chat_id=chat_id,
                message_id=message_id,
                reply_markup=reply_markup,
            )
        )

    async def delete_message(self, chat_id: ChatId, message_id: int) -> bool:
        return await self(DeleteMessage(chat_id=chat_id, message_id=message_id))

    # ── Callbacks ─────────────────────────────────────────────────────

    async def answer_callback_query(
        self,
        callback_query_id: str,
        *,
        text: str | None = None,
        show_alert: bool | None = None,
        url: str | None = None,
        cache_time: int | None = None,
    ) -> bool:
        return await self(
            AnswerCallbackQuery(
                callback_query_id=callback_query_id,
                text=text,
                show_alert=show_alert,
                url=url,
                cache_time=cache_time,
            )
        )

    async def answer_callback(
        self,
        callback: CallbackQuery,
        text: str | None = None,
        *,
        show_alert: bool | None = None,
        url: str | None = None,
        cache_time: int | None = None,
    ) -> bool:
        return await self.answer_callback_query(
            callback.id,
            text=text,
            show_alert=show_alert,
            url=url,
            cache_time=cache_time,
        )

    # ── Media, Location, Contact & Stickers (with optional file_id cache) ─

    async def send_photo(
        self,
        chat_id: ChatId,
        photo: MediaInput,
        *,
        caption: str | None = None,
        parse_mode: ParseMode | str | None = None,
        caption_entities: list[MessageEntity] | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        resolved, cache_key = await self._resolve_cached_media("photo", photo)
        msg = await self(
            SendPhoto(
                chat_id=chat_id,
                photo=resolved,
                caption=caption,
                parse_mode=self._resolve_parse_mode(parse_mode, caption_entities),
                caption_entities=caption_entities,
                reply_markup=reply_markup,
            )
        )
        await self._store_cached_media("photo", cache_key, msg)
        return msg

    async def send_document(
        self,
        chat_id: ChatId,
        document: MediaInput,
        *,
        thumb: Path | bytes | InputFile | None = None,
        caption: str | None = None,
        parse_mode: ParseMode | str | None = None,
        caption_entities: list[MessageEntity] | None = None,
        disable_content_type_detection: bool | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        resolved, cache_key = await self._resolve_cached_media("document", document)
        msg = await self(
            SendDocument(
                chat_id=chat_id,
                document=resolved,
                thumb=self._coerce_thumb(thumb),
                caption=caption,
                parse_mode=self._resolve_parse_mode(parse_mode, caption_entities),
                caption_entities=caption_entities,
                disable_content_type_detection=disable_content_type_detection,
                reply_markup=reply_markup,
            )
        )
        await self._store_cached_media("document", cache_key, msg)
        return msg

    async def send_video(
        self,
        chat_id: ChatId,
        video: MediaInput,
        *,
        duration: int | None = None,
        width: int | None = None,
        height: int | None = None,
        thumb: Path | bytes | InputFile | None = None,
        caption: str | None = None,
        parse_mode: ParseMode | str | None = None,
        caption_entities: list[MessageEntity] | None = None,
        supports_streaming: bool | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        resolved, cache_key = await self._resolve_cached_media("video", video)
        msg = await self(
            SendVideo(
                chat_id=chat_id,
                video=resolved,
                duration=duration,
                width=width,
                height=height,
                thumb=self._coerce_thumb(thumb),
                caption=caption,
                parse_mode=self._resolve_parse_mode(parse_mode, caption_entities),
                caption_entities=caption_entities,
                supports_streaming=supports_streaming,
                reply_markup=reply_markup,
            )
        )
        await self._store_cached_media("video", cache_key, msg)
        return msg

    async def send_audio(
        self,
        chat_id: ChatId,
        audio: MediaInput,
        *,
        caption: str | None = None,
        parse_mode: ParseMode | str | None = None,
        caption_entities: list[MessageEntity] | None = None,
        duration: int | None = None,
        performer: str | None = None,
        title: str | None = None,
        thumb: Path | bytes | InputFile | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        resolved, cache_key = await self._resolve_cached_media("audio", audio)
        msg = await self(
            SendAudio(
                chat_id=chat_id,
                audio=resolved,
                caption=caption,
                parse_mode=self._resolve_parse_mode(parse_mode, caption_entities),
                caption_entities=caption_entities,
                duration=duration,
                performer=performer,
                title=title,
                thumb=self._coerce_thumb(thumb),
                reply_markup=reply_markup,
            )
        )
        await self._store_cached_media("audio", cache_key, msg)
        return msg

    async def send_animation(
        self,
        chat_id: ChatId,
        animation: MediaInput,
        *,
        duration: int | None = None,
        width: int | None = None,
        height: int | None = None,
        thumb: Path | bytes | InputFile | None = None,
        caption: str | None = None,
        parse_mode: ParseMode | str | None = None,
        caption_entities: list[MessageEntity] | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        resolved, cache_key = await self._resolve_cached_media("animation", animation)
        msg = await self(
            SendAnimation(
                chat_id=chat_id,
                animation=resolved,
                duration=duration,
                width=width,
                height=height,
                thumb=self._coerce_thumb(thumb),
                caption=caption,
                parse_mode=self._resolve_parse_mode(parse_mode, caption_entities),
                caption_entities=caption_entities,
                reply_markup=reply_markup,
            )
        )
        await self._store_cached_media("animation", cache_key, msg)
        return msg

    async def send_voice(
        self,
        chat_id: ChatId,
        voice: MediaInput,
        *,
        caption: str | None = None,
        parse_mode: ParseMode | str | None = None,
        caption_entities: list[MessageEntity] | None = None,
        duration: int | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        resolved, cache_key = await self._resolve_cached_media("voice", voice)
        msg = await self(
            SendVoice(
                chat_id=chat_id,
                voice=resolved,
                caption=caption,
                parse_mode=self._resolve_parse_mode(parse_mode, caption_entities),
                caption_entities=caption_entities,
                duration=duration,
                reply_markup=reply_markup,
            )
        )
        await self._store_cached_media("voice", cache_key, msg)
        return msg

    async def send_video_note(
        self,
        chat_id: ChatId,
        video_note: MediaInput,
        *,
        duration: int | None = None,
        length: int | None = None,
        thumb: Path | bytes | InputFile | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        resolved, cache_key = await self._resolve_cached_media("video_note", video_note)
        msg = await self(
            SendVideoNote(
                chat_id=chat_id,
                video_note=resolved,
                duration=duration,
                length=length,
                thumb=self._coerce_thumb(thumb),
                reply_markup=reply_markup,
            )
        )
        await self._store_cached_media("video_note", cache_key, msg)
        return msg

    async def send_media_group(
        self,
        chat_id: ChatId,
        media: list[InputMedia],
    ) -> list[Message]:
        return await self(SendMediaGroup(chat_id=chat_id, media=media))

    async def send_location(
        self,
        chat_id: ChatId,
        latitude: float,
        longitude: float,
        *,
        horizontal_accuracy: float | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        return await self(
            SendLocation(
                chat_id=chat_id,
                latitude=latitude,
                longitude=longitude,
                horizontal_accuracy=horizontal_accuracy,
                reply_markup=reply_markup,
            )
        )

    async def send_contact(
        self,
        chat_id: ChatId,
        phone_number: str,
        first_name: str,
        *,
        last_name: str | None = None,
        vcard: str | None = None,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        return await self(
            SendContact(
                chat_id=chat_id,
                phone_number=phone_number,
                first_name=first_name,
                last_name=last_name,
                vcard=vcard,
                reply_markup=reply_markup,
            )
        )

    async def send_sticker(
        self,
        chat_id: ChatId,
        sticker: MediaInput,
        *,
        reply_markup: ReplyMarkup | dict[str, Any] | None = None,
    ) -> Message:
        resolved, cache_key = await self._resolve_cached_media("sticker", sticker)
        msg = await self(
            SendSticker(
                chat_id=chat_id,
                sticker=resolved,
                reply_markup=reply_markup,
            )
        )
        await self._store_cached_media("sticker", cache_key, msg)
        return msg

    # ── Files & Downloads ─────────────────────────────────────────────

    async def get_file(self, file_id: str) -> File:
        return await self(GetFile(file_id=file_id))

    async def download_file(
        self,
        file_path: str,
        destination: str | Path | None = None,
    ) -> bytes | Path:
        dest = Path(destination) if destination is not None else None
        return await self.session.download_file(self._token, file_path, destination=dest)

    async def download(
        self,
        file_id: str,
        destination: str | Path | None = None,
    ) -> bytes | Path:
        file_info = await self.get_file(file_id)
        if not file_info.file_path:
            raise SPlusError(f"Server did not return file_path for file_id={file_id}")
        return await self.download_file(file_info.file_path, destination=destination)
