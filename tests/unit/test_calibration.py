from __future__ import annotations

import asyncio
import sys
import types
import unittest
from pathlib import Path
from typing import Any, TypeVar

from splusx import (
    BaseMethod,
    BaseSession,
    Dispatcher,
    GetMe,
    RateLimiter,
    SPlusBot,
    SPlusConfig,
    SPlusConfigError,
    SPlusRateLimitError,
    SPlusServerError,
    SPlusUnauthorizedError,
    __version__,
)
from splusx.exceptions import build_api_error
from splusx.transport.aiohttp import AiohttpSession

T = TypeVar("T")


class FailingSession(BaseSession):
    def __init__(self, exc: Exception) -> None:
        self.exc = exc
        self.calls = 0

    async def make_request(self, token: str, method: BaseMethod[T]) -> T:
        self.calls += 1
        raise self.exc

    async def download_file(self, token: str, file_path: str, destination: Path | None = None) -> bytes | Path:
        raise self.exc

    async def close(self) -> None:
        return None


class CalibrationTests(unittest.IsolatedAsyncioTestCase):
    def test_version_and_server_error_builder(self) -> None:
        self.assertEqual(__version__, "0.6.0")
        err = build_api_error(method="getMe", description="Bad Gateway", error_code=502)
        self.assertIsInstance(err, SPlusServerError)
        self.assertEqual(err.error_code, 502)

    def test_config_proxy_and_user_agent_validation(self) -> None:
        cfg = SPlusConfig(proxy="http://127.0.0.1:8080", user_agent="my-bot/1.0")
        self.assertEqual(cfg.proxy, "http://127.0.0.1:8080")
        self.assertEqual(cfg.user_agent, "my-bot/1.0")
        with self.assertRaises(SPlusConfigError):
            SPlusConfig(proxy="ftp://bad-proxy")

    async def test_poll_fails_fast_on_unauthorized(self) -> None:
        session = FailingSession(
            SPlusUnauthorizedError("Unauthorized", method="getUpdates", error_code=401)
        )
        bot = SPlusBot("12345:valid_format_token", session=session)
        with self.assertRaises(SPlusUnauthorizedError):
            async for _ in bot.poll(error_sleep=0.01):
                pass
        self.assertEqual(session.calls, 1)

    async def test_rate_limiter_prunes_expired_chat_entries(self) -> None:
        limiter = RateLimiter(rate=5000, per=1.0, burst=5000, per_chat_interval=0.001)
        for i in range(1100):
            limiter._chat_next_allowed[f"chat_{i}"] = 0.0  # already expired
        await limiter.acquire(chat_id="fresh_chat")
        self.assertLessEqual(len(limiter._chat_next_allowed), 2)
        self.assertIn("fresh_chat", limiter._chat_next_allowed)

    async def test_persistent_503_plain_text_raises_server_error(self) -> None:
        class FakeResponse:
            status = 503

            async def text(self) -> str:
                return "upstream connect error or disconnect/reset before headers"

            async def __aenter__(self) -> FakeResponse:
                return self

            async def __aexit__(self, *args: object) -> None:
                return None

        class FakeClientSession:
            closed = False

            def __init__(self, **kwargs: Any) -> None:
                self.init_kwargs = kwargs
                self.post_kwargs: list[dict[str, Any]] = []

            def post(self, url: str, **kwargs: Any) -> FakeResponse:
                self.post_kwargs.append(kwargs)
                return FakeResponse()

            async def close(self) -> None:
                self.closed = True

        fake_aiohttp = types.ModuleType("aiohttp")
        fake_aiohttp.ClientError = RuntimeError  # type: ignore[attr-defined]
        fake_aiohttp.TCPConnector = lambda **kw: object()  # type: ignore[attr-defined]
        fake_aiohttp.ClientTimeout = lambda **kw: kw  # type: ignore[attr-defined]
        created: list[FakeClientSession] = []

        def make_client(**kw: Any) -> FakeClientSession:
            cs = FakeClientSession(**kw)
            created.append(cs)
            return cs

        fake_aiohttp.ClientSession = make_client  # type: ignore[attr-defined]

        prev = sys.modules.get("aiohttp")
        sys.modules["aiohttp"] = fake_aiohttp
        try:
            cfg = SPlusConfig(max_retries=1, retry_backoff=0.001, proxy="http://127.0.0.1:8080")
            session = AiohttpSession(cfg)
            with self.assertRaises(SPlusServerError) as ctx:
                await session.make_request("12345:secret", GetMe())
            self.assertEqual(ctx.exception.error_code, 503)
            self.assertIn("upstream connect error", ctx.exception.description)
            self.assertEqual(created[0].init_kwargs["headers"]["User-Agent"], "splusx/0.6.0")
            self.assertEqual(created[0].post_kwargs[0]["proxy"], "http://127.0.0.1:8080")
            await session.close()
        finally:
            if prev is None:
                sys.modules.pop("aiohttp", None)
            else:
                sys.modules["aiohttp"] = prev

    async def test_dispatcher_clean_cancellation(self) -> None:
        class SlowSession(BaseSession):
            async def make_request(self, token: str, method: BaseMethod[T]) -> T:
                await asyncio.sleep(5.0)
                return []  # type: ignore[return-value]

            async def download_file(self, token: str, file_path: str, destination: Path | None = None) -> bytes | Path:
                return b""

            async def close(self) -> None:
                return None

        dp = Dispatcher()
        bot = SPlusBot("12345:secret", session=SlowSession())
        task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
        await asyncio.sleep(0.03)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task


    def test_reply_keyboard_str_shorthand_and_blockquote_entities(self) -> None:
        from splusx import EntityType, ReplyKeyboardMarkup

        kb = ReplyKeyboardMarkup(keyboard=[["بله", "خیر"]], resize_keyboard=True)
        self.assertEqual(kb.keyboard[0][0].text, "بله")
        self.assertEqual(kb.keyboard[0][1].text, "خیر")
        self.assertEqual(EntityType.BLOCKQUOTE, "blockquote")
        self.assertEqual(EntityType.EXPANDABLE_BLOCKQUOTE, "expandable_blockquote")


if __name__ == "__main__":
    unittest.main()
