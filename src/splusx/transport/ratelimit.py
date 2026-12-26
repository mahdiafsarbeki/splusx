"""Async token-bucket RateLimiter with optional per-chat throttling."""

from __future__ import annotations

import asyncio
import time
from typing import Any


class RateLimiter:
    """Non-blocking async token-bucket rate limiter for outgoing API calls.

    Example:
        limiter = RateLimiter(rate=25, per=1.0, per_chat_interval=0.05)
        bot = SPlusBot(token, rate_limiter=limiter)
    """

    _PRUNE_THRESHOLD = 1024

    def __init__(
        self,
        *,
        rate: float = 25.0,
        per: float = 1.0,
        burst: int | None = None,
        per_chat_interval: float = 0.0,
    ) -> None:
        if rate <= 0 or per <= 0:
            raise ValueError("rate and per must be positive")
        if per_chat_interval < 0:
            raise ValueError("per_chat_interval cannot be negative")

        self.rate = rate
        self.per = per
        self.capacity = float(burst if burst is not None else max(1, int(rate)))
        self.per_chat_interval = per_chat_interval

        self._tokens = self.capacity
        self._last_refill = time.monotonic()
        self._chat_next_allowed: dict[Any, float] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, chat_id: Any = None) -> float:
        """Wait until a request slot is available. Returns total seconds waited."""
        waited = 0.0
        while True:
            sleep_for = 0.0
            async with self._lock:
                now = time.monotonic()
                elapsed = now - self._last_refill
                if elapsed > 0:
                    self._tokens = min(self.capacity, self._tokens + elapsed * (self.rate / self.per))
                    self._last_refill = now

                if len(self._chat_next_allowed) > self._PRUNE_THRESHOLD:
                    self._chat_next_allowed = {
                        cid: ts for cid, ts in self._chat_next_allowed.items() if ts > now
                    }

                chat_wait = 0.0
                if chat_id is not None and self.per_chat_interval > 0:
                    next_ok = self._chat_next_allowed.get(chat_id, 0.0)
                    if next_ok > now:
                        chat_wait = next_ok - now

                if self._tokens >= 1.0 and chat_wait == 0.0:
                    self._tokens -= 1.0
                    if chat_id is not None and self.per_chat_interval > 0:
                        self._chat_next_allowed[chat_id] = now + self.per_chat_interval
                    return waited

                token_wait = (1.0 - self._tokens) * (self.per / self.rate) if self._tokens < 1.0 else 0.0
                sleep_for = max(token_wait, chat_wait)

            if sleep_for > 0:
                await asyncio.sleep(sleep_for)
                waited += sleep_for
