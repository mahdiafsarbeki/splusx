"""Middleware base class and built-in LoggingMiddleware."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any

from splusx.exceptions import SPlusError
import logging

from splusx.logging import classify_error, get_logger, is_update_logs_enabled
from splusx.types.update import Update

NextHandler = Callable[[Update, dict[str, Any]], Awaitable[Any]]

logger = get_logger("runtime.middleware")


class BaseMiddleware(ABC):
    """Intercept updates before and after handlers run."""

    @abstractmethod
    async def __call__(
        self,
        handler: NextHandler,
        update: Update,
        data: dict[str, Any],
    ) -> Any: ...


class LoggingMiddleware(BaseMiddleware):
    """Logs update processing lifecycle and clean diagnostics without duplicate tracebacks."""

    async def __call__(
        self,
        handler: NextHandler,
        update: Update,
        data: dict[str, Any],
    ) -> Any:
        started = time.perf_counter()
        try:
            result = await handler(update, data)
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            lvl = logging.INFO if is_update_logs_enabled() else logging.DEBUG
            logger.log(
                lvl,
                "OK update #%d [%s] (%.0fms)",
                update.update_id,
                update.event_type,
                duration_ms,
                extra={"update_id": update.update_id, "duration_ms": duration_ms},
            )
            return result
        except Exception as exc:
            if getattr(exc, "_splus_logged", False):
                raise
            duration_ms = round((time.perf_counter() - started) * 1000, 1)
            setattr(exc, "_splus_logged", True)
            if isinstance(exc, SPlusError):
                kind, level, clean_msg = classify_error(exc)
                logger.log(
                    level,
                    "[%s] %s (update #%d, %.0fms)",
                    kind,
                    clean_msg,
                    update.update_id,
                    duration_ms,
                    extra={
                        "update_id": update.update_id,
                        "duration_ms": duration_ms,
                        "error_kind": kind,
                    },
                )
            else:
                logger.exception(
                    "Unhandled error in update_id=%d (%s) after %.1fms",
                    update.update_id,
                    update.event_type,
                    duration_ms,
                    extra={
                        "update_id": update.update_id,
                        "duration_ms": duration_ms,
                        "error_kind": "UNEXPECTED_ERROR",
                    },
                )
            raise
