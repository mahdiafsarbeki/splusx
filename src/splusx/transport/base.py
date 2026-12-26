"""Abstract session interface for splusx transports."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Self, TypeVar

from splusx.methods.base import BaseMethod

T = TypeVar("T")


class BaseSession(ABC):
    """Protocol/ABC for HTTP transports so aiohttp/httpx/mock sessions are swappable."""

    @abstractmethod
    async def make_request(self, token: str, method: BaseMethod[T]) -> T:
        """Execute an API method and return its parsed response."""

    @abstractmethod
    async def download_file(
        self,
        token: str,
        file_path: str,
        destination: Path | None = None,
    ) -> bytes | Path:
        """Download a file from Soroush Plus file storage to bytes or disk."""

    @abstractmethod
    async def close(self) -> None:
        """Release underlying network connections."""

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        await self.close()
