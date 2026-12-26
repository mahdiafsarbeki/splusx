"""Opt-in file_id cache to avoid re-uploading identical media files."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from collections import OrderedDict
from pathlib import Path

from splusx.types.base import InputFile


class BaseFileCache(ABC):
    """Interface for caching uploaded file_ids by content fingerprint."""

    @abstractmethod
    async def get(self, key: str) -> str | None: ...

    @abstractmethod
    async def set(self, key: str, file_id: str) -> None: ...

    @abstractmethod
    async def clear(self) -> None: ...


class MemoryFileCache(BaseFileCache):
    """Bounded LRU in-memory file_id cache."""

    def __init__(self, *, max_size: int = 512) -> None:
        if max_size < 1:
            raise ValueError("max_size must be at least 1")
        self.max_size = max_size
        self._store: OrderedDict[str, str] = OrderedDict()

    async def get(self, key: str) -> str | None:
        value = self._store.get(key)
        if value is not None:
            self._store.move_to_end(key)
        return value

    async def set(self, key: str, file_id: str) -> None:
        self._store[key] = file_id
        self._store.move_to_end(key)
        while len(self._store) > self.max_size:
            self._store.popitem(last=False)

    async def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)


def compute_media_fingerprint(kind: str, source: Path | bytes | InputFile) -> str | None:
    """Compute a deterministic SHA-256 cache key for local files or raw bytes."""
    hasher = hashlib.sha256()
    hasher.update(kind.encode("utf-8"))
    hasher.update(b":")

    if isinstance(source, Path):
        if not source.is_file():
            return None
        hasher.update(source.read_bytes())
        return hasher.hexdigest()
    if isinstance(source, bytes):
        hasher.update(source)
        return hasher.hexdigest()
    if isinstance(source, InputFile):
        if isinstance(source.source, Path) and source.source.is_file():
            hasher.update(source.source.read_bytes())
            return hasher.hexdigest()
        if isinstance(source.source, bytes):
            hasher.update(source.source)
            return hasher.hexdigest()
    return None
