"""Minimal Phase 1 Echo Bot example for Soroush Plus."""

from __future__ import annotations

import asyncio
import os

from splusx import ParseMode, SPlusBot, setup_logging


async def main() -> None:
    setup_logging("INFO")

    token = os.environ.get("SPLUS_BOT_TOKEN")
    if not token:
        raise SystemExit("Set SPLUS_BOT_TOKEN environment variable first.")

    async with SPlusBot(token, default_parse_mode=ParseMode.HTML) as bot:
        me = await bot.get_me()
        print(f"Bot ready: {me.full_name} (@{me.username}, id={me.id})")

        async for update in bot.poll(timeout=30):
            msg = update.message
            if not msg or not msg.text:
                continue

            if msg.command == "start":
                await bot.reply(msg, "سلام! من با <b>splusx</b> بالا اومدم.")
            else:
                await bot.reply(msg, f"گفتی: <code>{msg.text}</code>")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
