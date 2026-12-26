"""Clean, compact, token-safe English diagnostic logging for splusx."""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any, TextIO

from splusx.exceptions import (
    SPlusAPIError,
    SPlusBadRequestError,
    SPlusConfigError,
    SPlusDecodeError,
    SPlusNetworkError,
    SPlusRateLimitError,
    SPlusServerError,
    SPlusUnauthorizedError,
)

ROOT_LOGGER_NAME = "splusx"

# Matches bot tokens in URLs or plain text like: bot123456:ABC-DEF_xyz
_TOKEN_URL_RE = re.compile(r"(bot)\d+:[A-Za-z0-9_-]{8,}")

# Short, aligned component labels for compact single-line console output.
_COMPONENT_TAGS: dict[str, str] = {
    "splusx": "core",
    "splusx.transport": "http",
    "splusx.polling": "poll",
    "splusx.client": "bot ",
    "splusx.runtime.dispatcher": "dp  ",
    "splusx.runtime.middleware": "mw  ",
    "splusx.runtime.router": "rtr ",
    "splusx.runtime.webhook": "wh  ",
}

_SHORT_LEVELS: dict[int, str] = {
    logging.DEBUG: "DEBUG",
    logging.INFO: "INFO ",
    logging.WARNING: "WARN ",
    logging.ERROR: "ERROR",
    logging.CRITICAL: "CRIT ",
}

_LOG_UPDATES: bool = False


def is_update_logs_enabled() -> bool:
    """Return True if per-update INFO logs are enabled (off by default)."""
    return _LOG_UPDATES


def set_update_logs(enabled: bool) -> None:
    """Turn per-update INFO logs on or off at runtime (defaults to off)."""
    global _LOG_UPDATES
    _LOG_UPDATES = bool(enabled)


# Ensure library never emits "No handler found" warnings if host app doesn't configure logging.
logging.getLogger(ROOT_LOGGER_NAME).addHandler(logging.NullHandler())


def mask_token(text: str) -> str:
    """Redact bot tokens from URLs or log strings."""
    return _TOKEN_URL_RE.sub(r"\1<REDACTED>", text)


def classify_error(
    exc: BaseException,
    *,
    method: str | None = None,
) -> tuple[str, int, str]:
    """Classify an exception into (error_kind, log_level, concise_english_message)."""
    target_exc = exc.cause if isinstance(exc, SPlusNetworkError) and exc.cause is not None else exc
    raw_name = type(target_exc).__name__.lower()
    raw_text = mask_token(str(target_exc))
    raw_lower = raw_text.lower()
    api_method = method or getattr(exc, "method", None) or ""
    on_method = f" on {api_method}" if api_method else ""

    if isinstance(exc, SPlusUnauthorizedError):
        return (
            "AUTH_INVALID",
            logging.ERROR,
            "Invalid bot token (401)",
        )

    if isinstance(exc, SPlusConfigError):
        return ("CONFIG_ERROR", logging.ERROR, f"Invalid config/token: {raw_text}")

    if isinstance(exc, SPlusRateLimitError):
        wait = exc.retry_after
        m = f"{api_method} " if api_method else ""
        if wait is not None:
            return ("RATE_LIMIT", logging.WARNING, f"{m}(429) - wait {wait}s")
        return ("RATE_LIMIT", logging.WARNING, f"{m}rate limited (429)")

    if isinstance(exc, SPlusServerError):
        code = exc.error_code or 500
        lvl = logging.WARNING if code in (502, 503, 504) else logging.ERROR
        return ("SERVER_DOWN", lvl, f"Server unavailable (HTTP {code})")

    if isinstance(exc, SPlusBadRequestError):
        desc = mask_token(exc.description)
        desc_l = desc.lower()
        if "message is not modified" in desc_l:
            return ("MESSAGE_NOT_MODIFIED", logging.WARNING, "Edit skipped (same content)")
        if any(
            k in desc_l
            for k in (
                "chat not found",
                "user not found",
                "message to edit not found",
                "message to delete not found",
            )
        ):
            return ("NOT_FOUND", logging.WARNING, f"Target not found (400){on_method}")
        if any(k in desc_l for k in ("too big", "too large", "file size")):
            return ("FILE_TOO_LARGE", logging.ERROR, f"File too large (400){on_method}")
        clean_desc = desc[13:] if desc.lower().startswith("bad request: ") else desc
        prefix = f"{api_method} (400)" if api_method else "Bad request (400)"
        return ("BAD_REQUEST", logging.ERROR, f"{prefix}: {clean_desc}")

    if isinstance(exc, SPlusAPIError):
        desc = mask_token(exc.description)
        return ("API_ERROR", logging.ERROR, f"API error ({exc.error_code}){on_method}: {desc}")

    if isinstance(exc, SPlusDecodeError):
        return ("DECODE_ERROR", logging.ERROR, f"Invalid response from server{on_method}")

    if (
        "dns" in raw_name
        or "gaierror" in raw_name
        or "getaddrinfo" in raw_lower
        or "could not contact dns" in raw_lower
        or "name or service not known" in raw_lower
        or "temporary failure in name resolution" in raw_lower
    ):
        return (
            "DNS_FAILED",
            logging.WARNING,
            "No internet or DNS error",
        )

    if isinstance(target_exc, TimeoutError) or "timeout" in raw_name or "timed out" in raw_lower:
        return (
            "TIMEOUT",
            logging.WARNING,
            "Request timed out (slow network)",
        )

    if "ssl" in raw_name or "proxy" in raw_name or "certificate" in raw_lower or "proxy" in raw_lower:
        return (
            "SSL_OR_PROXY",
            logging.ERROR,
            "SSL or proxy error",
        )

    if isinstance(exc, SPlusNetworkError) or any(
        k in raw_name for k in ("clienterror", "connector", "disconnected", "connection", "oserror")
    ):
        return (
            "CONNECTION_LOST",
            logging.WARNING,
            "Connection lost",
        )

    return (
        "UNEXPECTED_ERROR",
        logging.ERROR,
        f"Unexpected {type(exc).__name__}: {mask_token(str(exc))}",
    )


def describe_error(exc: BaseException, *, method: str | None = None) -> str:
    """Return a formatted '[ERROR_KIND] message' string for any exception."""
    kind, _, message = classify_error(exc, method=method)
    return f"[{kind}] {message}"


class TokenMaskFilter(logging.Filter):
    """Logging filter that automatically redacts Soroush Plus bot tokens."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_token(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    mask_token(arg) if isinstance(arg, str) else arg for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: mask_token(v) if isinstance(v, str) else v for k, v in record.args.items()
                }
        return True


class _ConsoleFormatter(logging.Formatter):
    """Compact, aligned, single-line console log formatter."""

    _COLORS = {
        logging.DEBUG: "\033[36m",       # Cyan
        logging.INFO: "\033[32m",        # Green
        logging.WARNING: "\033[33m",     # Yellow
        logging.ERROR: "\033[31m",       # Red
        logging.CRITICAL: "\033[1;31m",  # Bold Red
    }
    _RESET = "\033[0m"
    _DIM = "\033[2m"

    def __init__(self, *, use_color: bool = True) -> None:
        super().__init__()
        self.use_color = use_color

    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        level = _SHORT_LEVELS.get(record.levelno, f"{record.levelname[:5]:<5}")
        tag = _COMPONENT_TAGS.get(record.name, record.name.rsplit(".", maxsplit=1)[-1][:4].ljust(4))
        message = mask_token(record.getMessage())

        if self.use_color:
            color = self._COLORS.get(record.levelno, "")
            line = (
                f"{self._DIM}{ts}{self._RESET} | "
                f"{color}{level}{self._RESET} | "
                f"{self._DIM}{tag}{self._RESET} | "
                f"{message}"
            )
        else:
            line = f"{ts} | {level} | {tag} | {message}"

        if record.exc_info:
            exc_text = mask_token(self.formatException(record.exc_info))
            line = f"{line}\n{exc_text}"
        return line


class _JsonFormatter(logging.Formatter):
    """Structured JSON formatter for production log pipelines."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": mask_token(record.getMessage()),
        }
        for key in ("method", "duration_ms", "status", "attempt", "retry_after", "update_id", "error_kind"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = mask_token(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def _enable_windows_ansi(stream: TextIO) -> bool:
    """Enable VT100 ANSI color processing on Windows consoles; return False if unsupported."""
    if sys.platform != "win32":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        std_handle = -12 if stream is sys.stderr else -11
        handle = kernel32.GetStdHandle(std_handle)
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        enable_vt = 0x0004
        if mode.value & enable_vt:
            return True
        return bool(kernel32.SetConsoleMode(handle, mode.value | enable_vt))
    except Exception:
        return False


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a child logger under the 'splusx' namespace."""
    if not name:
        return logging.getLogger(ROOT_LOGGER_NAME)
    if name == ROOT_LOGGER_NAME or name.startswith(f"{ROOT_LOGGER_NAME}."):
        return logging.getLogger(name)
    return logging.getLogger(f"{ROOT_LOGGER_NAME}.{name}")



class _BelowWarningFilter(logging.Filter):
    """Allow only DEBUG and INFO records (sent to stdout)."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno < logging.WARNING


def _has_active_handlers(logger: logging.Logger) -> bool:
    return any(not isinstance(h, logging.NullHandler) for h in logger.handlers)


def ensure_default_logging(debug: bool = False) -> logging.Logger:
    """Initialize default INFO logging if the application has not configured logging yet."""
    logger = logging.getLogger(ROOT_LOGGER_NAME)
    if not _has_active_handlers(logger):
        return setup_logging(logging.DEBUG if debug else logging.INFO)
    return logger


def set_debug(enabled: bool) -> logging.Logger:
    """Turn splusx DEBUG logs on or off at runtime (defaults to off / INFO)."""
    logger = logging.getLogger(ROOT_LOGGER_NAME)
    target_level = logging.DEBUG if enabled else logging.INFO
    if not _has_active_handlers(logger):
        return setup_logging(target_level)
    logger.setLevel(target_level)
    for h in logger.handlers:
        if isinstance(h, logging.NullHandler):
            continue
        if getattr(h, "_splus_err_only", False):
            h.setLevel(logging.WARNING)
        else:
            h.setLevel(target_level)
    return logger


def _make_formatter(target_stream: TextIO, *, json_format: bool, color: bool) -> logging.Formatter:
    if json_format:
        return _JsonFormatter()
    use_color = (
        color
        and hasattr(target_stream, "isatty")
        and bool(target_stream.isatty())
        and _enable_windows_ansi(target_stream)
    )
    return _ConsoleFormatter(use_color=use_color)


def setup_logging(
    level: int | str = logging.INFO,
    *,
    debug: bool | None = None,
    json_format: bool = False,
    color: bool = True,
    stream: TextIO | None = None,
) -> logging.Logger:
    """Configure clean, aligned English diagnostic logging for splusx.

    When `stream` is omitted, DEBUG/INFO go to `sys.stdout` (clean/blue in IDLE)
    and WARNING/ERROR/CRITICAL go to `sys.stderr` (highlighted red in IDLE).
    """
    logger = logging.getLogger(ROOT_LOGGER_NAME)
    if debug is not None:
        resolved_level = logging.DEBUG if debug else logging.INFO
    else:
        resolved_level = level if isinstance(level, int) else getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(resolved_level)

    logger.handlers = [h for h in logger.handlers if isinstance(h, logging.NullHandler)]

    if stream is not None:
        handler = logging.StreamHandler(stream)
        handler.setLevel(resolved_level)
        handler.addFilter(TokenMaskFilter())
        handler.setFormatter(_make_formatter(stream, json_format=json_format, color=color))
        logger.addHandler(handler)
    else:
        out_handler = logging.StreamHandler(sys.stdout)
        out_handler.setLevel(resolved_level)
        out_handler.addFilter(TokenMaskFilter())
        out_handler.addFilter(_BelowWarningFilter())
        out_handler.setFormatter(_make_formatter(sys.stdout, json_format=json_format, color=color))

        err_handler = logging.StreamHandler(sys.stderr)
        err_handler.setLevel(max(resolved_level, logging.WARNING))
        err_handler.addFilter(TokenMaskFilter())
        err_handler.setFormatter(_make_formatter(sys.stderr, json_format=json_format, color=color))
        setattr(err_handler, "_splus_err_only", True)

        logger.addHandler(out_handler)
        logger.addHandler(err_handler)

    logger.propagate = False
    return logger
