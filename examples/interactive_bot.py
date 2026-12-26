"""Phase 2 Interactive Bot example: Inline/Reply keyboards, callbacks, editing, and media."""

from __future__ import annotations

import asyncio
import os

from splusx import (
    InlineKeyboardBuilder,
    ParseMode,
    ReplyKeyboardBuilder,
    ReplyKeyboardRemove,
    SPlusBot,
    setup_logging,
)


async def main() -> None:
    setup_logging("INFO")
    token = os.environ.get("SPLUS_BOT_TOKEN")
    if not token:
        raise SystemExit("Set SPLUS_BOT_TOKEN environment variable first.")

    inline_menu = (
        InlineKeyboardBuilder()
        .button("وضعیت سرویس", callback_data="status")
        .button("ارسال لوکیشن نمونه", callback_data="loc")
        .button("حذف منو", callback_data="close")
        .adjust(2, 1)
        .as_markup()
    )

    reply_menu = (
        ReplyKeyboardBuilder()
        .button("ارسال شماره", request_contact=True)
        .button("ارسال موقعیت", request_location=True)
        .button("بستن کیبورد")
        .adjust(2, 1)
        .as_markup(resize_keyboard=True)
    )

    async with SPlusBot(token, default_parse_mode=ParseMode.HTML) as bot:
        async for update in bot.poll(timeout=30):
            if update.message:
                msg = update.message
                if msg.command == "start":
                    await bot.reply(msg, "<b>منوی شیشه‌ای:</b>", reply_markup=inline_menu)
                elif msg.command == "keyboard":
                    await bot.reply(msg, "کیبورد پایین باز شد:", reply_markup=reply_menu)
                elif msg.text == "بستن کیبورد":
                    await bot.reply(msg, "کیبورد بسته شد.", reply_markup=ReplyKeyboardRemove())
            elif update.callback_query:
                cb = update.callback_query
                if cb.data == "status":
                    await bot.answer_callback(cb, "همه چی ردیفه!")
                    if cb.message:
                        await bot.edit_message_text(
                            cb.message.chat.id,
                            cb.message.message_id,
                            "<b>وضعیت:</b> آنلاین و آماده به کار",
                            reply_markup=inline_menu,
                        )
                elif cb.data == "loc" and cb.message:
                    await bot.answer_callback(cb, "در حال ارسال...")
                    await bot.send_location(cb.message.chat.id, 35.6892, 51.3890)
                elif cb.data == "close" and cb.message:
                    await bot.answer_callback(cb)
                    await bot.delete_message(cb.message.chat.id, cb.message.message_id)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
