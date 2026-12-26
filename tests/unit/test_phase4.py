"""Unit tests for splusx Phase 4 (RateLimiter, FileCache, SQLiteStorage, formatting, experimental)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from splusx import (
    MemoryFileCache,
    RateLimiter,
    SPlusBot,
    SQLiteStorage,
    SendPhoto,
    StorageKey,
    escape_html,
    escape_markdown_v2,
    split_text,
)
from splusx.methods.experimental import ChatAction, ForceReply, SendChatAction
from tests.unit.test_phase1 import MockSession


class TestFormattingAndExperimental(unittest.TestCase):
    def test_escape_html_and_markdown_v2(self) -> None:
        self.assertEqual(escape_html("<b>1 & 2</b>"), "&lt;b&gt;1 &amp; 2&lt;/b&gt;")
        escaped = escape_markdown_v2("hello_world *test* (v1.0)!")
        self.assertEqual(escaped, r"hello\_world \*test\* \(v1\.0\)\!")

    def test_split_text_boundaries(self) -> None:
        text = "line1\nline2\n" + ("word " * 20)
        parts = split_text(text, max_length=25)
        self.assertTrue(all(len(p) <= 25 for p in parts))
        self.assertGreater(len(parts), 2)

    def test_experimental_methods_build_payload(self) -> None:
        act = SendChatAction(chat_id=10, action=ChatAction.TYPING)
        payload, files = act.build_request_data()
        self.assertEqual(payload, {"chat_id": 10, "action": ChatAction.TYPING})
        self.assertEqual(files, {})
        self.assertTrue(ForceReply(selective=True).force_reply)


class TestRateLimiterFileCacheAndSQLite(unittest.IsolatedAsyncioTestCase):
    async def test_rate_limiter_throttles_burst(self) -> None:
        limiter = RateLimiter(rate=50.0, per=1.0, burst=2, per_chat_interval=0.02)
        w1 = await limiter.acquire(chat_id=1)
        w2 = await limiter.acquire(chat_id=1)
        self.assertEqual(w1, 0.0)
        self.assertGreaterEqual(w2, 0.015)

    async def test_file_cache_reuses_file_id_on_second_upload(self) -> None:
        photo_resp = {
            "message_id": 1,
            "date": 1700000000,
            "chat": {"id": 10, "type": "private"},
            "photo": [
                {"file_id": "cached_id_777", "file_unique_id": "u1", "width": 500, "height": 500}
            ],
        }
        session = MockSession(responses=[photo_resp, photo_resp])
        cache = MemoryFileCache(max_size=10)

        async with SPlusBot("100:TOKEN", session=session, file_cache=cache) as bot:
            await bot.send_photo(10, b"SAME_IMAGE_BYTES")
            await bot.send_photo(20, b"SAME_IMAGE_BYTES")

        _, first_call = session.calls[0]
        _, second_call = session.calls[1]
        self.assertIsInstance(first_call, SendPhoto)
        self.assertIsInstance(second_call, SendPhoto)
        _, first_files = first_call.build_request_data()
        second_payload, second_files = second_call.build_request_data()
        self.assertIn("photo", first_files)
        self.assertEqual(second_files, {})
        self.assertEqual(second_payload["photo"], "cached_id_777")

    async def test_sqlite_storage_persists_across_instances(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "fsm.sqlite3"
            key = StorageKey(bot_id=100, chat_id=55, user_id=77)

            s1 = SQLiteStorage(db_path)
            await s1.set_state(key, "Ticket:body")
            await s1.update_data(key, subject="سوال")
            await s1.close()

            s2 = SQLiteStorage(db_path)
            self.assertEqual(await s2.get_state(key), "Ticket:body")
            self.assertEqual(await s2.get_data(key), {"subject": "سوال"})
            await s2.clear(key)
            self.assertIsNone(await s2.get_state(key))
            self.assertEqual(await s2.get_data(key), {})
            await s2.close()


if __name__ == "__main__":
    unittest.main()
