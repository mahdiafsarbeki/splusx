# splusx

[](https://pypi.org/project/splusx/)
[](https://pypi.org/project/splusx/)
[License: MIT](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Fmahdiafsarbeki%2Fsplusx%2Fblob%2Fmain%2FLICENSE)

Modern, fast, async, and fully typed Python framework & client for the **official Soroush Plus Bot API** (`https://api.splus.ir`).

- **PyPI:** [https://pypi.org/project/splusx/](https://pypi.org/project/splusx/)
- **GitHub:** [https://github.com/mahdiafsarbeki/splusx](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Fmahdiafsarbeki%2Fsplusx)
- **Official Channel:** [https://splus.ir/splusx_lib](https://splus.ir/splusx_lib)
- **Python Support:** `>= 3.12` (verified on Python 3.12 – 3.14)

## Features

- **Full Official API Coverage:** All documented Soroush Plus Bot API types and methods (messages, media, inline & reply keyboards, callbacks, webhooks, bot commands, and experimental endpoints).
- **Modern Async Runtime:** `Dispatcher`, `Router`, composable `Filter`s (`Command`, `Text`, `Regex`, `HasMedia`, `ChatTypeFilter`, `StateFilter`), `Middleware`, and `FSMContext` with `MemoryStorage` and `SQLiteStorage`.
- **Production Ready:** Built-in per-chat `RateLimiter`, `MemoryFileCache` (avoids re-uploading identical media), resilient Long Polling with silent idle-drop recovery, and `WebhookServer`.
- **Clean Developer UX:** Compact aligned English logs (`stdout` for `INFO`/`DEBUG`, `stderr` for `WARN`/`ERROR`), automatic token masking, smart error classification, and an IDLE/CMD-safe startup banner.

## Installation

```bash
pip install splusx
```

## Examples

Every example below is complete and ready to run — just replace `BOT_TOKEN` at the top with your token from `@botfather`.

### 1. Quick Start (`/start` & Echo)

```python
import asyncio
from splusx import Command, Dispatcher, Message, SPlusBot

BOT_TOKEN = "YOUR_BOT_TOKEN"

dp = Dispatcher()


@dp.message(Command("start"))
async def on_start(message: Message, bot: SPlusBot) -> None:
    await bot.reply(message, "Hello! Bot is online with splusx.")


@dp.message()
async def on_echo(message: Message, bot: SPlusBot) -> None:
    if message.text:
        await bot.reply(message, f"You said: {message.text}")


async def main() -> None:
    async with SPlusBot(BOT_TOKEN) as bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

### 2. Inline Keyboards & Callback Queries

```python
import asyncio
from splusx import (
    CallbackQuery,
    Command,
    Dispatcher,
    InlineKeyboardBuilder,
    Message,
    SPlusBot,
)

BOT_TOKEN = "YOUR_BOT_TOKEN"

dp = Dispatcher()


@dp.message(Command("menu"))
async def show_menu(message: Message, bot: SPlusBot) -> None:
    keyboard = (
        InlineKeyboardBuilder()
        .button("Ping", callback_data="action:ping")
        .button("Info", callback_data="action:info")
        .button("Official Channel", url="https://splus.ir/splusx_lib")
        .adjust(2, 1)
        .build()
    )
    await bot.reply(message, "Choose an option:", reply_markup=keyboard)


@dp.callback_query()
async def on_callback(query: CallbackQuery, bot: SPlusBot) -> None:
    if query.data == "action:ping":
        await bot.answer_callback_query(query.id, text="Pong!")
    elif query.data == "action:info" and query.message:
        await bot.answer_callback_query(query.id)
        await bot.edit_message_text(
            chat_id=query.message.chat.id,
            message_id=query.message.message_id,
            text="Powered by splusx (https://splus.ir/splusx_lib)",
        )


async def main() -> None:
    async with SPlusBot(BOT_TOKEN) as bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

### 3. Reply Keyboards & Removing Keyboards

```python
import asyncio
from splusx import (
    Command,
    Dispatcher,
    Message,
    ReplyKeyboardBuilder,
    ReplyKeyboardRemove,
    SPlusBot,
    Text,
)

BOT_TOKEN = "YOUR_BOT_TOKEN"

dp = Dispatcher()


@dp.message(Command("panel"))
async def open_panel(message: Message, bot: SPlusBot) -> None:
    keyboard = (
        ReplyKeyboardBuilder()
        .button("Profile")
        .button("Help")
        .button("Close")
        .adjust(2, 1)
        .build(resize_keyboard=True)
    )
    await bot.reply(message, "Select a button:", reply_markup=keyboard)


@dp.message(Text("Close"))
async def close_panel(message: Message, bot: SPlusBot) -> None:
    await bot.reply(message, "Keyboard closed.", reply_markup=ReplyKeyboardRemove())


async def main() -> None:
    async with SPlusBot(BOT_TOKEN) as bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

### 4. Sending & Receiving Media (with File Cache)

`MemoryFileCache` automatically caches `file_id` after the first upload so repeated sends of the same file are instant.

```python
import asyncio
from pathlib import Path
from splusx import Command, Dispatcher, HasMedia, MemoryFileCache, Message, SPlusBot

BOT_TOKEN = "YOUR_BOT_TOKEN"

dp = Dispatcher()


@dp.message(Command("photo"))
async def send_sample_photo(message: Message, bot: SPlusBot) -> None:
    await bot.send_photo(
        chat_id=message.chat.id,
        photo=Path("banner.png"),
        caption="Uploaded cleanly with splusx!",
    )


@dp.message(HasMedia())
async def on_media(message: Message, bot: SPlusBot) -> None:
    await bot.reply(message, "Media received!")


async def main() -> None:
    async with SPlusBot(BOT_TOKEN, file_cache=MemoryFileCache()) as bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

### 5. Multi-Step Forms with FSM (`StatesGroup`)

```python
import asyncio
from splusx import (
    Command,
    Dispatcher,
    FSMContext,
    Message,
    SPlusBot,
    State,
    StateFilter,
    StatesGroup,
)

BOT_TOKEN = "YOUR_BOT_TOKEN"

dp = Dispatcher()


class RegisterForm(StatesGroup):
    name = State()
    age = State()


@dp.message(Command("register"))
async def start_register(message: Message, bot: SPlusBot, state: FSMContext) -> None:
    await state.set_state(RegisterForm.name)
    await bot.reply(message, "What is your name?")


@dp.message(StateFilter(RegisterForm.name))
async def process_name(message: Message, bot: SPlusBot, state: FSMContext) -> None:
    await state.update_data(name=message.text or "")
    await state.set_state(RegisterForm.age)
    await bot.reply(message, "How old are you?")


@dp.message(StateFilter(RegisterForm.age))
async def process_age(message: Message, bot: SPlusBot, state: FSMContext) -> None:
    data = await state.get_data()
    name = data.get("name", "")
    age = message.text or ""
    await state.clear()
    await bot.reply(message, f"Saved! Name: {name}, Age: {age}")


async def main() -> None:
    async with SPlusBot(BOT_TOKEN) as bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

### 6. Modular Routers & Regex Filters

```python
import asyncio
from splusx import Command, Dispatcher, Message, Regex, Router, SPlusBot

BOT_TOKEN = "YOUR_BOT_TOKEN"

admin_router = Router(name="admin")
dp = Dispatcher()


@admin_router.message(Command("status"))
async def on_status(message: Message, bot: SPlusBot) -> None:
    await bot.reply(message, "All systems operational.")


@admin_router.message(Regex(r"^#order-\d+$"))
async def on_order_code(message: Message, bot: SPlusBot) -> None:
    await bot.reply(message, f"Tracking order: {message.text}")


dp.include_router(admin_router)


async def main() -> None:
    async with SPlusBot(BOT_TOKEN) as bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

### 7. Production Options (Rate Limiter, SQLite FSM, Logging & Banner)

```python
import asyncio
from splusx import (
    Dispatcher,
    MemoryFileCache,
    RateLimiter,
    SPlusBot,
    SQLiteStorage,
)

BOT_TOKEN = "YOUR_BOT_TOKEN"

dp = Dispatcher(storage=SQLiteStorage("bot_state.db"))


async def main() -> None:
    async with SPlusBot(
        BOT_TOKEN,
        rate_limiter=RateLimiter(max_per_second=20, per_chat_interval=0.5),
        file_cache=MemoryFileCache(),
        debug=False,        # Set True for verbose DEBUG logs
        log_updates=False,  # Set True to log every incoming update
        banner=True,        # Set False in Docker/CI/headless servers
    ) as bot:
        await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
```

## License

MIT License — see [LICENSE](https://www.google.com/search?q=LICENSE) for details.
