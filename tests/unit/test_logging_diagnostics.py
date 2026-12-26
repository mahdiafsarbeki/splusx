from __future__ import annotations

import io
import logging
import unittest

from splusx import (
    Dispatcher,
    LoggingMiddleware,
    Message,
    SPlusBadRequestError,
    SPlusBot,
    SPlusConfigError,
    SPlusNetworkError,
    SPlusRateLimitError,
    SPlusServerError,
    SPlusUnauthorizedError,
    Update,
    classify_error,
    describe_error,
    setup_logging,
)


class LoggingDiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    def test_classify_all_common_errors_english(self) -> None:
        cases = [
            (SPlusUnauthorizedError("Unauthorized", method="getMe", error_code=401), "AUTH_INVALID", logging.ERROR),
            (SPlusConfigError("bad token"), "CONFIG_ERROR", logging.ERROR),
            (SPlusRateLimitError("Too Many Requests", method="sendMessage", error_code=429, retry_after=5), "RATE_LIMIT", logging.WARNING),
            (SPlusServerError("Bad Gateway", method="getMe", error_code=502), "SERVER_DOWN", logging.WARNING),
            (
                SPlusBadRequestError(
                    "Bad Request: message is not modified: specified new message content...",
                    method="editMessageText",
                    error_code=400,
                ),
                "MESSAGE_NOT_MODIFIED",
                logging.WARNING,
            ),
            (
                SPlusBadRequestError("Bad Request: chat not found", method="sendMessage", error_code=400),
                "NOT_FOUND",
                logging.WARNING,
            ),
            (
                SPlusNetworkError(
                    "Cannot connect",
                    method="getMe",
                    cause=OSError("Could not contact DNS servers"),
                ),
                "DNS_FAILED",
                logging.WARNING,
            ),
            (
                SPlusNetworkError("Timeout", method="sendMessage", cause=TimeoutError("timed out")),
                "TIMEOUT",
                logging.WARNING,
            ),
        ]

        for exc, expected_kind, expected_level in cases:
            kind, lvl, msg = classify_error(exc)
            self.assertEqual(kind, expected_kind)
            self.assertEqual(lvl, expected_level)
            self.assertTrue(msg.isascii())
            self.assertIn(f"[{expected_kind}]", describe_error(exc))

    async def test_logging_middleware_clean_single_line_format(self) -> None:
        buf = io.StringIO()
        setup_logging("INFO", color=False, stream=buf)

        dp = Dispatcher()
        dp.middleware(LoggingMiddleware())

        @dp.message()
        async def boom(msg: Message) -> None:
            raise SPlusBadRequestError(
                "Bad Request: message is not modified",
                method="editMessageText",
                error_code=400,
            )

        bot = SPlusBot("12345:secret_token_12345")
        upd = Update.model_validate(
            {
                "update_id": 99,
                "message": {"message_id": 1, "date": 1700000000, "chat": {"id": 10, "type": "private"}, "text": "hi"},
            }
        )
        with self.assertRaises(SPlusBadRequestError) as ctx:
            await dp.feed_update(bot, upd)

        self.assertTrue(getattr(ctx.exception, "_splus_logged", False))
        output = buf.getvalue()
        self.assertIn("| WARN  | mw   | [MESSAGE_NOT_MODIFIED]", output)
        self.assertNotIn("Traceback (most recent call last)", output)


    async def test_no_duplicate_log_when_already_logged_by_transport(self) -> None:
        buf = io.StringIO()
        setup_logging("INFO", color=False, stream=buf)

        dp = Dispatcher()
        dp.middleware(LoggingMiddleware())

        @dp.message()
        async def boom(msg: Message) -> None:
            err = SPlusBadRequestError(
                "Bad Request: message is not modified",
                method="editMessageText",
                error_code=400,
            )
            setattr(err, "_splus_logged", True)
            raise err

        bot = SPlusBot("12345:secret_token_12345")
        upd = Update.model_validate(
            {
                "update_id": 100,
                "message": {"message_id": 2, "date": 1700000000, "chat": {"id": 10, "type": "private"}, "text": "hi"},
            }
        )
        with self.assertRaises(SPlusBadRequestError):
            await dp.feed_update(bot, upd)

        self.assertEqual(buf.getvalue().strip(), "")


    def test_stdout_stderr_split_and_set_debug(self) -> None:
        import sys
        from unittest.mock import patch
        from splusx import get_logger, set_debug

        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with patch.object(sys, "stdout", out_buf), patch.object(sys, "stderr", err_buf):
            setup_logging(debug=False, color=False)
            log = get_logger("client")
            log.debug("hidden debug line")
            log.info("Bot started -> @demo_bot")
            log.warning("[DNS_FAILED] Internet offline")
            log.error("[AUTH_INVALID] Bad token")

            set_debug(True)
            log.debug("visible debug line")

            bot = SPlusBot("12345:secret_token_12345")
            bot.set_debug(False)
            log.debug("hidden again")

        out_text = out_buf.getvalue()
        err_text = err_buf.getvalue()
        self.assertIn("Bot started -> @demo_bot", out_text)
        self.assertIn("visible debug line", out_text)
        self.assertNotIn("hidden debug line", out_text)
        self.assertNotIn("hidden again", out_text)
        self.assertNotIn("DNS_FAILED", out_text)
        self.assertIn("DNS_FAILED", err_text)
        self.assertIn("AUTH_INVALID", err_text)
        self.assertNotIn("Bot started", err_text)


    async def test_update_logs_off_by_default_and_toggleable(self) -> None:
        from splusx import set_update_logs

        buf = io.StringIO()
        setup_logging("INFO", color=False, stream=buf)
        set_update_logs(False)

        dp = Dispatcher()
        dp.middleware(LoggingMiddleware())

        @dp.message()
        async def ok_handler(msg: Message) -> None:
            return None

        bot = SPlusBot("12345:secret_token_12345")
        upd = Update.model_validate(
            {
                "update_id": 200,
                "message": {"message_id": 5, "date": 1700000000, "chat": {"id": 10, "type": "private"}, "text": "hi"},
            }
        )
        await dp.feed_update(bot, upd)
        self.assertEqual(buf.getvalue().strip(), "")

        bot.set_update_logs(True)
        await dp.feed_update(bot, upd)
        self.assertIn("OK update #200 [message]", buf.getvalue())
        bot.set_update_logs(False)

    def test_startup_banner_alignment_idle_and_ascii_fallback(self) -> None:
        import io
        import re
        from splusx import print_banner, render_banner

        ansi_re = re.compile(r"\x1b\[[0-9;]*m")

        # Plain / IDLE mode: 9 identical 80-char box lines + 1 centered channel footer
        plain = render_banner(version="0.6.0", color=False, unicode_box=True)
        self.assertNotIn("\x1b[", plain)
        lines = plain.splitlines()
        self.assertEqual(len(lines), 10)
        box_lines = lines[:9]
        self.assertEqual({len(line) for line in box_lines}, {80})
        self.assertIn("███████", box_lines[2])
        self.assertIn("[• ONLINE]", box_lines[-1])
        self.assertIn("[v0.6.0]", box_lines[-1])
        self.assertIn("[READY]", box_lines[-1])
        self.assertIn("Channel: https://splus.ir/splusx_lib", lines[-1])

        # Omitting channel_url yields only the 9-line box
        no_footer = render_banner(version="0.6.0", channel_url=None, color=False, unicode_box=True)
        self.assertEqual(len(no_footer.splitlines()), 9)

        # Colored terminal mode: has ANSI codes, stripped lines match plain identically
        colored = render_banner(version="0.6.0", color=True, unicode_box=True)
        self.assertIn("\x1b[", colored)
        stripped_lines = [ansi_re.sub("", line) for line in colored.splitlines()]
        self.assertEqual(stripped_lines, lines)

        # ASCII fallback for non-UTF8 streams
        ascii_box = render_banner(version="0.6.0", color=False, unicode_box=False)
        self.assertTrue(ascii_box.isascii())
        ascii_lines = ascii_box.splitlines()
        self.assertEqual(len(ascii_lines), 10)
        self.assertEqual({len(line) for line in ascii_lines[:9]}, {80})
        self.assertIn("#######", ascii_lines[2])
        self.assertIn("[* ONLINE]", ascii_lines[8])

        # print_banner writes cleanly to non-TTY stream (like IDLE) without ANSI codes
        buf = io.StringIO()
        out = print_banner(version="0.6.0", stream=buf)
        self.assertNotIn("\x1b[", buf.getvalue())
        self.assertIn("https://splus.ir/splusx_lib", out)

if __name__ == "__main__":
    unittest.main()
