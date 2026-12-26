"""Safe HTML / MarkdownV2 escaping and smart 4096-char message splitting."""

from __future__ import annotations

import html
import re

# Per Soroush Plus docs: _ * [ ] ( ) ~ ` > # + - = | { } . ! must be escaped in MarkdownV2
_MDV2_SPECIAL_RE = re.compile(r"([_*\[\]()~`>#+\-=|{}.!\\])")


def escape_html(text: str) -> str:
    """Escape &, <, >, and quotes for Soroush Plus HTML parse_mode."""
    return html.escape(text, quote=True)


def escape_markdown_v2(text: str) -> str:
    """Escape all special characters required by Soroush Plus MarkdownV2."""
    return _MDV2_SPECIAL_RE.sub(r"\\\1", text)


def split_text(text: str, *, max_length: int = 4096) -> list[str]:
    """Split long text cleanly into chunks <= max_length, preferring newline/space boundaries."""
    if max_length < 1:
        raise ValueError("max_length must be positive")
    if len(text) <= max_length:
        return [text]

    chunks: list[str] = []
    remaining = text
    while len(remaining) > max_length:
        window = remaining[:max_length]
        cut = window.rfind("\n")
        if cut < max_length // 2:
            cut = window.rfind(" ")
        if cut <= 0:
            cut = max_length
        chunks.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()

    if remaining:
        chunks.append(remaining)
    return chunks
