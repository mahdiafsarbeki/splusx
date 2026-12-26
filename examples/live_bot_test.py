"""Live test bot demonstrating Dispatcher, InlineKeyboard, Photo + FileCache, Edit, and Polling."""

from __future__ import annotations

import asyncio
import os
import struct
import zlib

from splusx import (
    CallbackData,
    CallbackQuery,
    Command,
    Dispatcher,
    InlineKeyboardBuilder,
    InputFile,
    LoggingMiddleware,
    MemoryFileCache,
    Message,
    RateLimiter,
    SPlusBot,
    setup_logging,
)


def make_test_png(width: int = 64, height: int = 64) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + b"\x1e\x90\xff" * width for _ in range(height))
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


TEST_PNG = make_test_png()
dp = Dispatcher()
dp.middleware(LoggingMiddleware())


def main_keyboard():
    return (
        InlineKeyboardBuilder()
        .button("پینگ ⚡", callback_data="ping")
        .button("ارسال عکس 🖼️", callback_data="photo")
        .button("ویرایش پیام ✏️", callback_data="edit")
        .adjust(2, 1)
        .as_markup()
    )


@dp.message(Command("start"))
async def on_start(message: Message, bot: SPlusBot) -> None:
    await bot.reply(
        message,
        "سلام! بات تست splusx v0.4.2 آنلاین است.\nیکی از دکمه‌های زیر را بزن:",
        reply_markup=main_keyboard(),
    )


@dp.callback_query(CallbackData("ping"))
async def on_ping(cb: CallbackQuery, bot: SPlusBot) -> None:
    await bot.answer_callback(cb, "پونگ! اتصال و CallbackQuery عالی کار می‌کنه ✅")


@dp.callback_query(CallbackData("photo"))
async def on_photo(cb: CallbackQuery, bot: SPlusBot) -> None:
    await bot.answer_callback(cb, "در حال ارسال عکس...")
    if cb.message is None:
        return
    await bot.send_photo(
        cb.message.chat.id,
        InputFile(source=TEST_PNG, filename="splus_test.png", content_type="image/png"),
        caption="این عکس با splusx فرستاده شد! یک بار دیگه بزن تا کش file_id رو ببینی 🚀",
    )


@dp.callback_query(CallbackData("edit"))
async def on_edit(cb: CallbackQuery, bot: SPlusBot) -> None:
    await bot.answer_callback(cb, "ویرایش شد!")
    if cb.message is None:
        return
    await bot.edit_message_text(
        cb.message.chat.id,
        cb.message.message_id,
        "متن پیام با موفقیت ویرایش شد ✅",
        reply_markup=main_keyboard(),
    )


@dp.message()
async def on_echo(message: Message, bot: SPlusBot) -> None:
    if message.text:
        await bot.reply(message, f"دریافت شد: {message.text}")


async def main() -> None:
    token = os.environ["SPLUS_BOT_TOKEN"]
    bot = SPlusBot(
        token,
        rate_limiter=RateLimiter(rate=20, per=1.0),
        file_cache=MemoryFileCache(),
        debug=False,  # برای دیدن لاگ‌های جزئی HTTP بزن True یا bot.set_debug(True)
    )
    async with bot:
        await dp.start_polling(bot, drop_pending_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
