"""Unit tests for splusx Phase 1 core (models, methods, client, logging, errors)."""

from __future__ import annotations

import io
import json
import logging
import unittest
from pathlib import Path
from typing import Any, TypeVar

from splusx import (
    BaseMethod,
    BaseSession,
    GetUpdates,
    InputFile,
    Message,
    ParseMode,
    SPlusBadRequestError,
    SPlusBot,
    SPlusConfig,
    SPlusConfigError,
    SPlusRateLimitError,
    SPlusUnauthorizedError,
    SendMessage,
    Update,
    setup_logging,
)
from splusx.exceptions import build_api_error
from splusx.logging import mask_token
from splusx.transport.aiohttp import AiohttpSession

T = TypeVar("T")


class MockSession(BaseSession):
    """In-memory session recording calls and returning canned responses."""

    def __init__(self, responses: list[Any], *, download_bytes: bytes = b"") -> None:
        self._responses = list(responses)
        self._download_bytes = download_bytes
        self.calls: list[tuple[str, BaseMethod[Any]]] = []
        self.downloads: list[tuple[str, str, Path | None]] = []
        self.closed = False

    async def make_request(self, token: str, method: BaseMethod[T]) -> T:
        self.calls.append((token, method))
        raw = self._responses.pop(0)
        if isinstance(raw, Exception):
            raise raw
        return method.parse_result(raw)

    async def download_file(
        self,
        token: str,
        file_path: str,
        destination: Path | None = None,
    ) -> bytes | Path:
        self.downloads.append((token, file_path, destination))
        if destination is not None:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(self._download_bytes)
            return destination
        return self._download_bytes

    async def close(self) -> None:
        self.closed = True


class TestConfigAndErrors(unittest.TestCase):
    def test_config_urls(self) -> None:
        cfg = SPlusConfig(api_base_url="https://api.splus.ir/")
        self.assertEqual(
            cfg.bot_url("123:SECRET", "getMe"),
            "https://api.splus.ir/bot123:SECRET/getMe",
        )
        self.assertEqual(
            cfg.file_url("123:SECRET", "/photos/a.jpg"),
            "https://api.splus.ir/file/bot123:SECRET/photos/a.jpg",
        )

    def test_invalid_config_raises(self) -> None:
        with self.assertRaises(SPlusConfigError):
            SPlusConfig(api_base_url="ftp://invalid")
        with self.assertRaises(SPlusConfigError):
            SPlusBot("invalid-token-without-colon")

    def test_error_factory_and_unwrap(self) -> None:
        err = build_api_error(
            method="sendMessage",
            description="Too Many Requests",
            error_code=429,
            retry_after=12,
        )
        self.assertIsInstance(err, SPlusRateLimitError)
        self.assertEqual(err.retry_after, 12)

        self.assertIsInstance(
            build_api_error(method="getMe", description="Unauthorized", error_code=401),
            SPlusUnauthorizedError,
        )
        self.assertIsInstance(
            build_api_error(method="sendMessage", description="Bad Request", error_code=400),
            SPlusBadRequestError,
        )

        self.assertEqual(
            AiohttpSession._unwrap_response("getMe", {"OK": True, "result": {"id": 1}}, 200),
            {"id": 1},
        )
        with self.assertRaises(SPlusRateLimitError) as ctx:
            AiohttpSession._unwrap_response(
                "sendMessage",
                {
                    "ok": False,
                    "error_code": 429,
                    "description": "Slow down",
                    "parameters": {"retry_after": 5},
                },
                429,
            )
        self.assertEqual(ctx.exception.retry_after, 5)


class TestModelsAndLogging(unittest.TestCase):
    def test_message_alias_zero_id_and_extra_fields(self) -> None:
        raw = {
            "message_id": 0,
            "date": 1700000000,
            "chat": {"id": 9007199254740991, "type": "private"},
            "from": {"id": 1234567890123, "is_bot": False, "first_name": "Ali", "last_name": "Rezaei"},
            "text": "/start@my_splus_bot hello world",
            "future_soroush_field": {"v": 2},
        }
        msg = Message.model_validate(raw)
        self.assertEqual(msg.message_id, 0)
        self.assertIsNotNone(msg.from_user)
        assert msg.from_user is not None
        self.assertEqual(msg.from_user.full_name, "Ali Rezaei")
        self.assertTrue(msg.is_command)
        self.assertEqual(msg.command, "start")
        self.assertEqual(msg.command_args, "hello world")
        self.assertEqual(msg.raw_extra["future_soroush_field"], {"v": 2})

    def test_token_redaction_in_logging(self) -> None:
        raw = "POST https://api.splus.ir/bot123456:ABC-DEF1234ghIkl_zyx57W2v1u/getMe failed"
        self.assertEqual(mask_token(raw), "POST https://api.splus.ir/bot<REDACTED>/getMe failed")

        buf = io.StringIO()
        log = setup_logging(logging.INFO, json_format=True, stream=buf)
        log.info("Calling https://api.splus.ir/bot999999:SUPER_SECRET_TOKEN_123/getMe")
        record = json.loads(buf.getvalue().strip())
        self.assertNotIn("SUPER_SECRET_TOKEN_123", record["message"])
        self.assertIn("bot<REDACTED>", record["message"])

    def test_input_file_bytes(self) -> None:
        f = InputFile(b"hello", filename="note.txt", content_type="text/plain")
        self.assertEqual(f.read_payload(), ("note.txt", b"hello", "text/plain"))


class TestClientAndPolling(unittest.IsolatedAsyncioTestCase):
    async def test_get_me_send_message_and_reply(self) -> None:
        session = MockSession(
            responses=[
                {"id": 100, "is_bot": True, "first_name": "TestBot", "username": "test_bot"},
                {
                    "message_id": 42,
                    "date": 1700000001,
                    "chat": {"id": 555, "type": "private"},
                    "text": "سلام",
                },
                {
                    "message_id": 43,
                    "date": 1700000002,
                    "chat": {"id": 555, "type": "private"},
                    "text": "پاسخ",
                },
            ]
        )

        async with SPlusBot("100:TOKEN_VALUE", session=session, default_parse_mode=ParseMode.HTML) as bot:
            self.assertEqual(bot.bot_id, 100)
            me = await bot.get_me()
            self.assertEqual(me.username, "test_bot")

            sent = await bot.send_message(555, "سلام")
            self.assertEqual(sent.message_id, 42)
            _, send_method = session.calls[1]
            self.assertIsInstance(send_method, SendMessage)
            payload, files = send_method.build_request_data()
            self.assertEqual(payload["parse_mode"], ParseMode.HTML)
            self.assertEqual(files, {})

            replied = await bot.reply(sent, "پاسخ")
            self.assertEqual(replied.message_id, 43)
            _, reply_method = session.calls[2]
            reply_payload, _ = reply_method.build_request_data()
            self.assertEqual(reply_payload["reply_to_message_id"], 42)

        self.assertFalse(session.closed)

    async def test_polling_tracks_offset(self) -> None:
        session = MockSession(
            responses=[
                [
                    {
                        "update_id": 10,
                        "message": {
                            "message_id": 1,
                            "date": 1700000010,
                            "chat": {"id": 7, "type": "private"},
                            "text": "hi",
                        },
                    },
                    {
                        "update_id": 11,
                        "message": {
                            "message_id": 2,
                            "date": 1700000011,
                            "chat": {"id": 7, "type": "private"},
                            "text": "bye",
                        },
                    },
                ],
                [
                    {
                        "update_id": 12,
                        "callback_query": {
                            "id": "cb1",
                            "from": {"id": 7, "is_bot": False, "first_name": "Sara"},
                            "data": "ok",
                        },
                    }
                ],
            ]
        )

        received: list[Update] = []
        async with SPlusBot("100:TOKEN_VALUE", session=session) as bot:
            async for upd in bot.poll(timeout=20):
                received.append(upd)
                if len(received) == 3:
                    break

        self.assertEqual([u.update_id for u in received], [10, 11, 12])
        self.assertEqual(received[2].event_type, "callback_query")
        assert received[2].callback_query is not None
        self.assertEqual(received[2].callback_query.from_user.first_name, "Sara")
        _, second_poll = session.calls[1]
        self.assertIsInstance(second_poll, GetUpdates)
        self.assertEqual(second_poll.offset, 12)


if __name__ == "__main__":
    unittest.main()
