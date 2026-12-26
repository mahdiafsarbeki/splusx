"""Secure Webhook handler and lightweight aiohttp WebhookServer for Soroush Plus."""

from __future__ import annotations

import hmac
import json
from typing import Any

from splusx.client.bot import SPlusBot
from splusx.logging import get_logger
from splusx.methods.base import BaseMethod
from splusx.runtime.dispatcher import Dispatcher
from splusx.types.update import Update

logger = get_logger("runtime.webhook")


def _serialize_direct_reply(method: BaseMethod[Any]) -> dict[str, Any] | None:
    """Serialize a BaseMethod into Soroush Plus webhook direct-reply JSON (when no files)."""
    payload, files = method.build_request_data()
    if files:
        # Direct JSON reply does not carry binary files; caller should execute normally instead.
        return None
    return {"method": method.__api_method__, **payload}


async def handle_webhook_payload(
    dispatcher: Dispatcher,
    bot: SPlusBot,
    raw_body: str | bytes | dict[str, Any],
    *,
    direct_reply: bool = True,
) -> dict[str, Any]:
    """Framework-agnostic webhook processor (works with FastAPI, Starlette, aiohttp, Django).

    Returns a dict suitable as the HTTP JSON response body (empty `{}` or a direct-reply method payload).
    """
    if isinstance(raw_body, (str, bytes)):
        data = json.loads(raw_body)
    else:
        data = raw_body

    update = Update.model_validate(data)
    result = await dispatcher.feed_update(bot, update)

    if direct_reply and isinstance(result, BaseMethod):
        reply_payload = _serialize_direct_reply(result)
        if reply_payload is not None:
            return reply_payload
        await bot(result)

    return {"ok": True}


class WebhookServer:
    """Lightweight aiohttp.web server with secret-path verification for Soroush Plus webhooks.

    Because Soroush Plus `setWebhook` does not support a `secret_token` header,
    this server validates a secret URL path segment using constant-time comparison.
    """

    def __init__(
        self,
        dispatcher: Dispatcher,
        bot: SPlusBot,
        *,
        secret_path: str,
        path_prefix: str = "/webhook",
        direct_reply: bool = True,
    ) -> None:
        if not secret_path or "/" in secret_path:
            raise ValueError("secret_path must be a non-empty single URL path segment")
        self.dispatcher = dispatcher
        self.bot = bot
        self._secret_path = secret_path
        self.path_prefix = path_prefix.rstrip("/")
        self.direct_reply = direct_reply

    @property
    def route_pattern(self) -> str:
        return f"{self.path_prefix}/{{secret}}"

    def verify_secret(self, candidate: str) -> bool:
        """Constant-time check of the incoming webhook path secret."""
        return hmac.compare_digest(candidate, self._secret_path)

    def build_app(self) -> Any:
        """Build an `aiohttp.web.Application` ready to run."""
        from aiohttp import web

        app = web.Application()

        async def _endpoint(request: Any) -> Any:
            candidate = request.match_info.get("secret", "")
            if not self.verify_secret(candidate):
                logger.warning("Rejected webhook request with invalid secret path")
                return web.json_response({"ok": False, "error": "forbidden"}, status=403)
            try:
                raw_text = await request.text()
                response_data = await handle_webhook_payload(
                    self.dispatcher,
                    self.bot,
                    raw_text,
                    direct_reply=self.direct_reply,
                )
                return web.json_response(response_data, status=200)
            except Exception:
                logger.exception("Error handling incoming webhook")
                return web.json_response({"ok": False}, status=500)

        app.router.add_post(self.route_pattern, _endpoint)
        return app

    async def run(self, host: str = "0.0.0.0", port: int = 8443) -> None:
        """Start the webhook HTTP server."""
        from aiohttp import web

        app = self.build_app()
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, host=host, port=port)
        await site.start()
        logger.info("WebhookServer listening on http://%s:%d%s/<secret>", host, port, self.path_prefix)
