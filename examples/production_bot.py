"""Phase 4 Production Bot Example: RateLimiter + FileCache + SQLite FSM + JSON Logs."""

from __future__ import annotations

import asyncio
import os

from splusx import (
    Command,
    Dispatcher,
    FSMContext,
    LoggingMiddleware,
    MemoryFileCache,
    Message,
    ParseMode,
    RateLimiter,
    SPlusBot,
    SQLiteStorage,
    State,
    StateFilter,
    StatesGroup,
    Text,
    escape_html,
    setup_logging,
    split_text,
)


class SupportTicket(StatesGroup):
    body = State()


async def main() -> None:
    setup_logging("INFO", json_format=bool(os.environ.get("JSON_LOGS")))
    token = os.environ.get("SPLUS_BOT_TOKEN")
    if not token:
        raise SystemExit("Set SPLUS_BOT_TOKEN environment variable first.")

    storage = SQLiteStorage("data/fsm_state.sqlite3")
    dp = Dispatcher(storage=storage)
    dp.middleware(LoggingMiddleware())

    @dp.message(Command("start"))
    async def on_start(msg: Message, bot: SPlusBot, state: FSMContext) -> None:
        await state.set_state(SupportTicket.body)
        await bot.reply(msg, "سلام! متن تیکت پشتیبانی خودت رو بفرست:")

    @dp.message(StateFilter(SupportTicket.body) & Text() & ~Command())
    async def on_ticket(msg: Message, bot: SPlusBot, state: FSMContext) -> None:
        safe_text = escape_html(msg.text or "")
        await state.clear()
        for chunk in split_text(f"<b>تیکت ثبت شد:</b>\n{safe_text}"):
            await bot.reply(msg, chunk)

    limiter = RateLimiter(rate=25.0, per=1.0, per_chat_interval=0.05)
    cache = MemoryFileCache(max_size=256)

    async with SPlusBot(
        token,
        default_parse_mode=ParseMode.HTML,
        rate_limiter=limiter,
        file_cache=cache,
    ) as bot:
        await dp.start_polling(bot, concurrency=16)


if __name__ == "__main__":
    asyncio.run(main())
