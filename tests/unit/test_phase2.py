"""Unit tests for splusx Phase 2 (keyboards, builders, callbacks, editing, media, downloads)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from splusx import (
    CallbackQuery,
    InlineKeyboardBuilder,
    InlineKeyboardButton,
    InputFile,
    InputMediaPhoto,
    InputMediaVideo,
    ParseMode,
    ReplyKeyboardBuilder,
    ReplyKeyboardRemove,
    SPlusBot,
    SendMediaGroup,
    SendPhoto,
    Update,
)
from tests.unit.test_phase1 import MockSession


class TestKeyboardsAndBuilders(unittest.TestCase):
    def test_inline_keyboard_builder_and_validation(self) -> None:
        markup = (
            InlineKeyboardBuilder()
            .button("A", callback_data="a")
            .button("B", callback_data="b")
            .button("Docs", url="https://soroushplus.com/p/documents")
            .adjust(2, 1)
            .as_markup()
        )
        self.assertEqual(len(markup.inline_keyboard), 2)
        self.assertEqual([b.text for b in markup.inline_keyboard[0]], ["A", "B"])
        self.assertEqual(markup.inline_keyboard[1][0].url, "https://soroushplus.com/p/documents")

        # callback_data > 64 bytes must fail validation
        with self.assertRaises(ValidationError):
            InlineKeyboardButton(text="Too long", callback_data="x" * 65)

    def test_reply_keyboard_builder_and_remove(self) -> None:
        kb = (
            ReplyKeyboardBuilder()
            .button("شماره من", request_contact=True)
            .button("موقعیت من", request_location=True)
            .adjust(2)
            .as_markup(one_time_keyboard=True, input_field_placeholder="انتخاب کن...")
        )
        self.assertTrue(kb.resize_keyboard)
        self.assertTrue(kb.one_time_keyboard)
        self.assertEqual(kb.keyboard[0][0].request_contact, True)
        self.assertTrue(ReplyKeyboardRemove().remove_keyboard)


class TestAttachMultipartResolution(unittest.TestCase):
    def test_send_media_group_extracts_nested_input_files(self) -> None:
        img_bytes = InputFile(b"PNGDATA", filename="a.png", content_type="image/png")
        vid_bytes = InputFile(b"MP4DATA", filename="b.mp4", content_type="video/mp4")

        method = SendMediaGroup(
            chat_id=123,
            media=[
                InputMediaPhoto(media=img_bytes, caption="عکس اول"),
                InputMediaVideo(media=vid_bytes, supports_streaming=True),
                InputMediaPhoto(media="existing_file_id_99"),
            ],
        )
        payload, files = method.build_request_data()
        self.assertEqual(payload["media"][0]["media"], "attach://attach_file_0")
        self.assertEqual(payload["media"][1]["media"], "attach://attach_file_1")
        self.assertEqual(payload["media"][2]["media"], "existing_file_id_99")
        self.assertIn("attach_file_0", files)
        self.assertIn("attach_file_1", files)
        self.assertEqual(len(files), 2)


class TestPhase2ClientMethods(unittest.IsolatedAsyncioTestCase):
    async def test_callbacks_edits_and_delete(self) -> None:
        msg_json = {
            "message_id": 50,
            "date": 1700000100,
            "chat": {"id": 99, "type": "private"},
            "text": "updated",
        }
        session = MockSession(responses=[True, msg_json, True, True])

        cb = CallbackQuery.model_validate(
            {
                "id": "cb_77",
                "from": {"id": 99, "is_bot": False, "first_name": "Reza"},
                "data": "approve",
                "message": msg_json,
            }
        )

        async with SPlusBot("100:TOKEN", session=session, default_parse_mode=ParseMode.HTML) as bot:
            self.assertTrue(await bot.answer_callback(cb, "انجام شد!", show_alert=True))
            edited = await bot.edit_message_text(99, 50, "<b>updated</b>")
            self.assertFalse(isinstance(edited, bool))
            self.assertTrue(await bot.edit_message_reply_markup(99, 50, reply_markup=None))
            self.assertTrue(await bot.delete_message(99, 50))

    async def test_send_photo_bytes_and_download_helper(self) -> None:
        photo_msg = {
            "message_id": 60,
            "date": 1700000200,
            "chat": {"id": 99, "type": "private"},
            "photo": [
                {"file_id": "f_small", "file_unique_id": "u1", "width": 100, "height": 100},
            ],
        }
        file_resp = {
            "file_id": "f_small",
            "file_unique_id": "u1",
            "file_size": 7,
            "file_path": "photos/file_1.jpg",
        }
        session = MockSession(responses=[photo_msg, file_resp], download_bytes=b"IMGDATA")

        async with SPlusBot("100:TOKEN", session=session) as bot:
            sent = await bot.send_photo(99, b"RAWJPG", caption="تست")
            self.assertIsNotNone(sent.photo)
            assert sent.photo is not None
            self.assertEqual(sent.photo[0].file_id, "f_small")

            _, photo_method = session.calls[0]
            self.assertIsInstance(photo_method, SendPhoto)
            _, files = photo_method.build_request_data()
            self.assertIn("photo", files)

            with tempfile.TemporaryDirectory() as tmp:
                out_path = Path(tmp) / "downloaded.jpg"
                saved = await bot.download("f_small", destination=out_path)
                self.assertEqual(saved, out_path)
                self.assertEqual(out_path.read_bytes(), b"IMGDATA")

    async def test_update_parses_typed_media_and_callback(self) -> None:
        upd = Update.model_validate(
            {
                "update_id": 500,
                "message": {
                    "message_id": 5,
                    "date": 1700000500,
                    "chat": {"id": 1, "type": "private"},
                    "location": {"latitude": 35.6892, "longitude": 51.3890},
                },
            }
        )
        assert upd.message is not None and upd.message.location is not None
        self.assertAlmostEqual(upd.message.location.latitude, 35.6892)


if __name__ == "__main__":
    unittest.main()
