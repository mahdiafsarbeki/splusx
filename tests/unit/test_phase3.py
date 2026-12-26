"""Unit tests for splusx Phase 3 (Router, Dispatcher, Filters, Middleware, FSM, Webhook, Commands)."""

from __future__ import annotations

import json
import unittest
from typing import Any

from splusx import (
    BaseMiddleware,
    BotCommand,
    BotCommandScopeAllPrivateChats,
    CallbackData,
    CallbackQuery,
    ChatType,
    ChatTypeFilter,
    Command,
    Dispatcher,
    FSMContext,
    HasMedia,
    Message,
    Regex,
    Router,
    SPlusBot,
    SendMessage,
    State,
    StateFilter,
    StatesGroup,
    Text,
    Update,
    WebhookServer,
    handle_webhook_payload,
)
from tests.unit.test_phase1 import MockSession


class RegForm(StatesGroup):
    name = State()
    age = State()


class InjectRoleMiddleware(BaseMiddleware):
    def __init__(self, trace: list[str]) -> None:
        self.trace = trace

    async def __call__(self, handler: Any, update: Update, data: dict[str, Any]) -> Any:
        self.trace.append(f"before:{update.update_id}")
        data["role"] = "admin"
        res = await handler(update, data)
        self.trace.append(f"after:{update.update_id}")
        return res


def _msg_update(update_id: int, text: str | None = None, **extra_msg: Any) -> Update:
    msg: dict[str, Any] = {
        "message_id": update_id,
        "date": 1700000000 + update_id,
        "chat": {"id": 42, "type": "private"},
        "from": {"id": 7, "is_bot": False, "first_name": "Ali"},
    }
    if text is not None:
        msg["text"] = text
    msg.update(extra_msg)
    return Update.model_validate({"update_id": update_id, "message": msg})


class TestRouterFiltersFSMAndMiddleware(unittest.IsolatedAsyncioTestCase):
    async def test_full_fsm_flow_with_subrouter_and_middleware(self) -> None:
        trace: list[str] = []
        dp = Dispatcher()
        dp.middleware(InjectRoleMiddleware(trace))

        sub = Router(name="registration")

        @sub.message(Command("start") & ChatTypeFilter(ChatType.PRIVATE))
        async def on_start(msg: Message, state: FSMContext, role: str) -> str:
            await state.set_state(RegForm.name)
            return f"started:{role}"

        @sub.message(StateFilter(RegForm.name) & Text() & ~Command())
        async def on_name(msg: Message, state: FSMContext) -> str:
            await state.update_data(name=msg.text)
            await state.set_state(RegForm.age)
            return f"got_name:{msg.text}"

        @sub.message(StateFilter(RegForm.age) & Regex(r"^\d+$"))
        async def on_age(msg: Message, state: FSMContext) -> dict[str, Any]:
            await state.update_data(age=int(msg.text or "0"))
            final_data = await state.get_data()
            await state.clear()
            return final_data

        dp.include_router(sub)

        session = MockSession(responses=[])
        async with SPlusBot("100:TOKEN", session=session) as bot:
            r1 = await dp.feed_update(bot, _msg_update(1, "/start"))
            r2 = await dp.feed_update(bot, _msg_update(2, "مهدی"))
            # Non-numeric age should NOT match Regex filter
            r_miss = await dp.feed_update(bot, _msg_update(3, "بیست"))
            r3 = await dp.feed_update(bot, _msg_update(4, "25"))

        self.assertEqual(r1, "started:admin")
        self.assertEqual(r2, "got_name:مهدی")
        self.assertIsNone(r_miss)
        self.assertEqual(r3, {"name": "مهدی", "age": 25})
        self.assertEqual(trace[:2], ["before:1", "after:1"])

    async def test_callback_filter_media_filter_and_error_handler(self) -> None:
        dp = Dispatcher()
        caught: list[str] = []

        @dp.callback(CallbackData("item:", prefix=True))
        async def on_item(cb: CallbackQuery) -> str:
            return f"clicked:{cb.data}"

        @dp.message(HasMedia("photo") | Text("عکس"))
        async def on_photo_or_word(msg: Message) -> str:
            return "media_matched"

        @dp.message(Command("boom"))
        async def on_boom(msg: Message) -> None:
            raise RuntimeError("kaboom")

        @dp.error()
        async def on_error(exc: Exception, update: Update) -> None:
            caught.append(f"{update.update_id}:{exc}")

        session = MockSession(responses=[])
        async with SPlusBot("100:TOKEN", session=session) as bot:
            cb_upd = Update.model_validate(
                {
                    "update_id": 10,
                    "callback_query": {
                        "id": "cb1",
                        "from": {"id": 7, "is_bot": False, "first_name": "Ali"},
                        "data": "item:42",
                    },
                }
            )
            self.assertEqual(await dp.feed_update(bot, cb_upd), "clicked:item:42")
            self.assertEqual(await dp.feed_update(bot, _msg_update(11, "عکس")), "media_matched")
            await dp.feed_update(bot, _msg_update(12, "/boom"))

        self.assertEqual(caught, ["12:kaboom"])


class TestWebhookAndCommands(unittest.IsolatedAsyncioTestCase):
    async def test_webhook_direct_reply_and_secret_verification(self) -> None:
        dp = Dispatcher()

        @dp.message(Command("ping"))
        async def on_ping(msg: Message) -> SendMessage:
            return SendMessage(chat_id=msg.chat.id, text="pong")

        session = MockSession(responses=[])
        async with SPlusBot("100:TOKEN", session=session) as bot:
            raw_json = json.dumps(_msg_update(20, "/ping").model_dump(by_alias=True, exclude_none=True))
            resp = await handle_webhook_payload(dp, bot, raw_json, direct_reply=True)
            self.assertEqual(resp, {"method": "sendMessage", "chat_id": 42, "text": "pong"})

            server = WebhookServer(dp, bot, secret_path="my_secret_123")
            self.assertTrue(server.verify_secret("my_secret_123"))
            self.assertFalse(server.verify_secret("wrong_secret"))

    async def test_commands_and_webhook_api_methods(self) -> None:
        session = MockSession(
            responses=[
                True,
                [{"command": "start", "description": "شروع"}],
                True,
                {"url": "https://example.com/webhook/s", "has_custom_certificate": False, "pending_update_count": 0},
                True,
            ]
        )
        async with SPlusBot("100:TOKEN", session=session) as bot:
            self.assertTrue(
                await bot.set_my_commands(
                    [BotCommand(command="start", description="شروع")],
                    scope=BotCommandScopeAllPrivateChats(),
                )
            )
            cmds = await bot.get_my_commands()
            self.assertEqual(cmds[0].command, "start")
            self.assertTrue(await bot.set_webhook("https://example.com/webhook/s", max_connections=40))
            info = await bot.get_webhook_info()
            self.assertEqual(info.url, "https://example.com/webhook/s")
            self.assertTrue(await bot.delete_webhook(drop_pending_updates=True))


if __name__ == "__main__":
    unittest.main()
