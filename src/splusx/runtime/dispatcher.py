"""Root Dispatcher coordinating FSM, concurrency, polling, and webhook update feeding."""

from __future__ import annotations

import asyncio
import signal
from typing import Any

from splusx.client.bot import SPlusBot
from splusx.exceptions import SPlusConfigError, SPlusError, SPlusUnauthorizedError
from splusx.banner import print_banner
from splusx.logging import classify_error, ensure_default_logging, get_logger
from splusx.runtime.fsm import BaseStorage, FSMContext, MemoryStorage, StorageKey
from splusx.runtime.router import Router
from splusx.types.update import Update

logger = get_logger("runtime.dispatcher")


def _extract_storage_key(bot: SPlusBot, update: Update) -> StorageKey | None:
    if update.message is not None:
        chat_id = update.message.chat.id
        user_id = update.message.from_user.id if update.message.from_user else chat_id
        return StorageKey(bot_id=bot.bot_id, chat_id=chat_id, user_id=user_id)
    if update.edited_message is not None:
        chat_id = update.edited_message.chat.id
        user_id = update.edited_message.from_user.id if update.edited_message.from_user else chat_id
        return StorageKey(bot_id=bot.bot_id, chat_id=chat_id, user_id=user_id)
    if update.callback_query is not None:
        user_id = update.callback_query.from_user.id
        chat_id = update.callback_query.message.chat.id if update.callback_query.message else user_id
        return StorageKey(bot_id=bot.bot_id, chat_id=chat_id, user_id=user_id)
    return None


class Dispatcher(Router):
    """Root update dispatcher with built-in FSM context injection and resilient polling."""

    def __init__(
        self,
        *,
        storage: BaseStorage | None = None,
        name: str = "dispatcher",
    ) -> None:
        super().__init__(name=name)
        self.storage: BaseStorage = storage or MemoryStorage()

    async def feed_update(
        self,
        bot: SPlusBot,
        update: Update,
        **extra_data: Any,
    ) -> Any:
        """Process a single Update through middlewares, filters, and matching handler."""
        data: dict[str, Any] = {
            "bot": bot,
            "update": update,
            "dispatcher": self,
            **extra_data,
        }
        key = _extract_storage_key(bot, update)
        if key is not None:
            data["state"] = FSMContext(self.storage, key)

        handled, result = await self._propagate(update, data)
        if not handled:
            logger.debug("No handler matched update_id=%d (%s)", update.update_id, update.event_type)
        return result

    async def start_polling(
        self,
        bot: SPlusBot,
        *,
        timeout: int = 30,
        limit: int = 100,
        allowed_updates: list[str] | None = None,
        drop_pending_updates: bool = False,
        concurrency: int = 16,
        handle_signals: bool = True,
        banner: bool | None = None,
    ) -> None:
        """Run long polling with bounded concurrency and graceful SIGINT/SIGTERM shutdown."""
        ensure_default_logging()
        show_banner = bot.banner if banner is None else banner
        bot_logger = get_logger("client")
        try:
            me = await bot.get_me()
            handle = f"@{me.username}" if me.username else me.first_name
            if show_banner:
                print_banner(status="ONLINE", state="READY")
            bot_logger.info("Bot started -> %s (id=%s)", handle, me.id)
        except (SPlusUnauthorizedError, SPlusConfigError):
            raise
        except SPlusError:
            if show_banner:
                print_banner(status="RETRYING", state="WAIT")
            bot_logger.info("Bot starting (retrying connection)...")

        if drop_pending_updates:
            await bot.delete_webhook(drop_pending_updates=True)

        stop_event = asyncio.Event()
        loop = asyncio.get_running_loop()
        installed_signals: list[signal.Signals] = []

        if handle_signals:
            for sig in (signal.SIGINT, signal.SIGTERM):
                try:
                    loop.add_signal_handler(sig, stop_event.set)
                    installed_signals.append(sig)
                except (NotImplementedError, RuntimeError):
                    pass

        semaphore = asyncio.Semaphore(max(1, concurrency))
        tasks: set[asyncio.Task[Any]] = set()

        async def _process(upd: Update) -> None:
            async with semaphore:
                try:
                    await self.feed_update(bot, upd)
                except Exception as exc:
                    if getattr(exc, "_splus_logged", False):
                        return
                    if isinstance(exc, SPlusError):
                        kind, level, clean_msg = classify_error(exc)
                        logger.log(
                            level,
                            "[%s] %s (update_id=%d)",
                            kind,
                            clean_msg,
                            upd.update_id,
                            extra={"update_id": upd.update_id, "error_kind": kind},
                        )
                    else:
                        logger.exception(
                            "Error while processing update_id=%d",
                            upd.update_id,
                            extra={"update_id": upd.update_id, "error_kind": "UNEXPECTED_ERROR"},
                        )

        poll_iter = bot.poll(timeout=timeout, limit=limit, allowed_updates=allowed_updates)
        logger.debug("Dispatcher ready (concurrency=%d)", concurrency)

        try:
            while not stop_event.is_set():
                next_task = asyncio.create_task(anext(poll_iter))
                stop_task = asyncio.create_task(stop_event.wait())
                done, pending = await asyncio.wait(
                    {next_task, stop_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for p in pending:
                    p.cancel()
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)
                if stop_task in done:
                    break
                update = next_task.result()
                task = asyncio.create_task(_process(update))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
        except StopAsyncIteration:
            pass
        finally:
            for sig in installed_signals:
                loop.remove_signal_handler(sig)
            if tasks:
                logger.info("Stopping: waiting for %d active task(s)...", len(tasks))
                await asyncio.gather(*tasks, return_exceptions=True)
            await self.storage.close()
            logger.debug("Dispatcher stopped")
