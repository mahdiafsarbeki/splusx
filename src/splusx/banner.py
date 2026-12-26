"""Clean, IDLE-safe startup terminal banner for splusx (bold double-border theme)."""

from __future__ import annotations

import os
import sys
from typing import TextIO

from splusx.logging import _enable_windows_ansi

DEFAULT_CHANNEL_URL = "https://splus.ir/splusx_lib"

_RESET = "\033[0m"
_BORDER = "\033[36m"
_TITLE = "\033[1;97m"
_ONLINE = "\033[1;32m"
_WARN = "\033[1;33m"
_VERSION = "\033[2;37m"
_STATE = "\033[36m"
_FOOTER = "\033[2;36m"

_UNICODE_TEST = "╔═╗║╚╝•█"

_DEFAULT_BLOCK_UNICODE: tuple[str, ...] = (
    "███████ ██████  ██      ██    ██ ███████ ██   ██",
    "██      ██   ██ ██      ██    ██ ██       ██ ██ ",
    "███████ ██████  ██      ██    ██ ███████   ███  ",
    "     ██ ██      ██      ██    ██      ██  ██ ██ ",
    "███████ ██      ███████  ██████  ███████ ██   ██",
)

_DEFAULT_BLOCK_ASCII: tuple[str, ...] = (
    "####### ######  ##      ##    ## ####### ##   ##",
    "##      ##   ## ##      ##    ## ##       ## ## ",
    "####### ######  ##      ##    ## #######   ###  ",
    "     ## ##      ##      ##    ##      ##  ## ## ",
    "####### ##      #######  ######  ####### ##   ##",
)


def _is_idle(stream: TextIO) -> bool:
    """Return True when running inside Python's IDLE shell."""
    if "idlelib.run" in sys.modules:
        return True
    mod = getattr(type(stream), "__module__", "")
    return isinstance(mod, str) and mod.startswith("idlelib")


def _supports_ansi(stream: TextIO) -> bool:
    """Return True only when the target stream safely renders ANSI colors."""
    if os.environ.get("NO_COLOR"):
        return False
    if _is_idle(stream):
        return False
    if not hasattr(stream, "isatty") or not stream.isatty():
        return False
    return _enable_windows_ansi(stream)


def _supports_unicode_box(stream: TextIO) -> bool:
    """Return True when the target stream encoding supports Unicode box/block chars."""
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        _UNICODE_TEST.encode(encoding)
        return True
    except (LookupError, UnicodeEncodeError):
        return False


def _default_version() -> str:
    from splusx import __version__

    return __version__


def render_banner(
    *,
    version: str | None = None,
    status: str = "ONLINE",
    state: str = "READY",
    title: str | None = None,
    channel_url: str | None = DEFAULT_CHANNEL_URL,
    color: bool = False,
    unicode_box: bool = True,
) -> str:
    """Render the official bold double-border splusx startup banner.

    Every box line is guaranteed to have identical visible width (80 chars by default)
    in any monospace font (Python IDLE on Windows, CMD, PowerShell, VS Code, Linux),
    with an optional centered channel footer directly beneath the frame.
    """
    ver = (version or _default_version()).lstrip("v")
    dot = "•" if unicode_box else "*"
    tl, h, tr, v, bl, br = ("╔", "═", "╗", "║", "╚", "╝") if unicode_box else ("+", "=", "+", "|", "+", "+")

    if title is None:
        title_lines = _DEFAULT_BLOCK_UNICODE if unicode_box else _DEFAULT_BLOCK_ASCII
    else:
        title_lines = (title,)

    max_title_len = max(len(line) for line in title_lines)

    badge_status = f"[{dot} {status}]"
    badge_ver = f"[v{ver}]"
    badge_state = f"[{state}]"
    badges_plain = f" {badge_status}  {badge_ver}  {badge_state} "

    inner_width = max(78, max_title_len + 8, len(badges_plain) + 6)
    if (inner_width - max_title_len) % 2 != 0:
        inner_width += 1
    total_width = inner_width + 2

    badge_rem = inner_width - len(badges_plain)
    bar_left = badge_rem // 2
    bar_right = badge_rem - bar_left

    lines: list[str] = []
    if color:
        status_color = _ONLINE if status.upper() == "ONLINE" else _WARN
        badges_colored = (
            f" {status_color}{badge_status}{_RESET}"
            f"  {_VERSION}{badge_ver}{_RESET}"
            f"  {_STATE}{badge_state}{_RESET} "
        )
        empty_line = f"{_BORDER}{v}{_RESET}{' ' * inner_width}{_BORDER}{v}{_RESET}"
        lines.append(f"{_BORDER}{tl}{h * inner_width}{tr}{_RESET}")
        lines.append(empty_line)
        for tline in title_lines:
            pad_left = (inner_width - len(tline)) // 2
            pad_right = inner_width - len(tline) - pad_left
            lines.append(
                f"{_BORDER}{v}{_RESET}"
                f"{' ' * pad_left}{_TITLE}{tline}{_RESET}{' ' * pad_right}"
                f"{_BORDER}{v}{_RESET}"
            )
        lines.append(empty_line)
        lines.append(
            f"{_BORDER}{bl}{h * bar_left}{_RESET}"
            f"{badges_colored}"
            f"{_BORDER}{h * bar_right}{br}{_RESET}"
        )
    else:
        empty_line = f"{v}{' ' * inner_width}{v}"
        lines.append(f"{tl}{h * inner_width}{tr}")
        lines.append(empty_line)
        for tline in title_lines:
            pad_left = (inner_width - len(tline)) // 2
            pad_right = inner_width - len(tline) - pad_left
            lines.append(f"{v}{' ' * pad_left}{tline}{' ' * pad_right}{v}")
        lines.append(empty_line)
        lines.append(f"{bl}{h * bar_left}{badges_plain}{h * bar_right}{br}")

    if channel_url:
        footer_text = f"Channel: {channel_url}"
        footer_pad = max(0, (total_width - len(footer_text)) // 2)
        if color:
            lines.append(f"{' ' * footer_pad}{_FOOTER}{footer_text}{_RESET}")
        else:
            lines.append(f"{' ' * footer_pad}{footer_text}")

    return "\n".join(lines)


def print_banner(
    *,
    version: str | None = None,
    status: str = "ONLINE",
    state: str = "READY",
    title: str | None = None,
    channel_url: str | None = DEFAULT_CHANNEL_URL,
    color: bool | None = None,
    unicode_box: bool | None = None,
    stream: TextIO | None = None,
) -> str:
    """Print the splusx startup banner to stdout (IDLE-safe) and return it."""
    target = stream or sys.stdout
    use_color = _supports_ansi(target) if color is None else color
    use_unicode = _supports_unicode_box(target) if unicode_box is None else unicode_box
    rendered = render_banner(
        version=version,
        status=status,
        state=state,
        title=title,
        channel_url=channel_url,
        color=use_color,
        unicode_box=use_unicode,
    )
    target.write(f"\n{rendered}\n\n")
    if hasattr(target, "flush"):
        target.flush()
    return rendered
