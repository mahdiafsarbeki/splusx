# splusx

Modern, fast, async, and fully typed Python framework & client for the **official Soroush Plus Bot API** (`https://api.splus.ir`).

- **Official Channel:** [https://splus.ir/splusx_lib](https://splus.ir/splusx_lib)
- **Python Support:** `>= 3.12` (verified on Python 3.12 – 3.14)
- **License:** MIT

## Features

- **Full Official API Coverage:** All documented Soroush Plus Bot API types and methods (messages, media, inline & reply keyboards, callbacks, webhooks, bot commands, and experimental endpoints).
- **Modern Async Runtime:** `Dispatcher`, `Router`, composable `Filter`s (`Command`, `Text`, `Regex`, `HasMedia`, `ChatTypeFilter`, `StateFilter`), `Middleware`, and `FSMContext` with `MemoryStorage` and `SQLiteStorage`.
- **Production Ready:** Built-in per-chat `RateLimiter`, `MemoryFileCache` (avoids re-uploading identical media), resilient Long Polling with silent transient-drop recovery, and `WebhookServer`.
- **Clean Developer UX:** Compact aligned English logs (`stdout` for `INFO`/`DEBUG`, `stderr` for `WARN`/`ERROR`), automatic token masking, smart error classification, and an IDLE/CMD-safe startup banner.

## Installation

```bash
pip install splusx
```

## Quick Start

```python
import asyncio
from splusx import Command, Dispatcher, Message, SPlusBot

dp = Dispatcher()


@dp.message(Command("start"))
async def on_start(message: Message, bot: SPlusBot) -> None:
    await bot.reply(message, "Hello! Bot is online with splusx.")


async def main() -> None:
    async with SPlusBot("YOUR_BOT_TOKEN") as bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

## Inline Keyboards & Callbacks

```python
from splusx import CallbackQuery, Command, Dispatcher, InlineKeyboardBuilder, Message, SPlusBot

dp = Dispatcher()


@dp.message(Command("menu"))
async def show_menu(message: Message, bot: SPlusBot) -> None:
    kb = (
        InlineKeyboardBuilder()
        .button("Ping", callback_data="ping")
        .button("Channel", url="https://splus.ir/splusx_lib")
        .adjust(2)
        .build()
    )
    await bot.reply(message, "Choose an option:", reply_markup=kb)


@dp.callback_query()
async def on_callback(query: CallbackQuery, bot: SPlusBot) -> None:
    await bot.answer_callback_query(query.id, text="Pong!")
```

## Logging & Startup Banner

```python
bot = SPlusBot(
    "YOUR_BOT_TOKEN",
    debug=False,        # Set True for verbose DEBUG logs
    log_updates=False,  # Set True to log every incoming update
    banner=True,        # Set False in Docker/CI/headless servers
)
```

## License

MIT License — see `LICENSE` for details.
