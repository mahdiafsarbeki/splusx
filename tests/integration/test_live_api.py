"""Optional live contract tests against https://api.splus.ir.

Run manually with:
    SPLUS_BOT_TOKEN="123:SECRET" SPLUS_TEST_CHAT_ID="999" \
      PYTHONPATH=src:. python3 -m unittest discover -s tests/integration -v
"""

from __future__ import annotations

import os
import unittest

from splusx import ParseMode, SPlusBot, setup_logging


@unittest.skipUnless(os.environ.get("SPLUS_BOT_TOKEN"), "Set SPLUS_BOT_TOKEN to run live API tests")
class TestLiveSoroushAPI(unittest.IsolatedAsyncioTestCase):
    async def test_live_contract(self) -> None:
        setup_logging("DEBUG")
        token = os.environ["SPLUS_BOT_TOKEN"]
        chat_id = os.environ.get("SPLUS_TEST_CHAT_ID")

        async with SPlusBot(token, default_parse_mode=ParseMode.HTML) as bot:
            me = await bot.get_me()
            self.assertTrue(me.is_bot)
            if me.raw_extra:
                print(f"[live contract] Undocumented User fields: {me.raw_extra}")

            info = await bot.get_webhook_info()
            self.assertIsInstance(info.pending_update_count, int)

            if chat_id:
                target: int | str = int(chat_id) if chat_id.lstrip("-").isdigit() else chat_id
                sent = await bot.send_message(target, "<b>splusx live test</b>")
                self.assertIsNotNone(sent.message_id)
                if sent.raw_extra:
                    print(f"[live contract] Undocumented Message fields: {sent.raw_extra}")

                await bot.edit_message_text(target, sent.message_id, "<b>splusx edited</b>")
                deleted = await bot.delete_message(target, sent.message_id)
                self.assertTrue(deleted)


if __name__ == "__main__":
    unittest.main()
