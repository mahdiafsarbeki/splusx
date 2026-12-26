"""Lightweight, pluggable Finite State Machine (FSM) for multi-step conversations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class State:
    """Represents a single conversation state inside a StatesGroup."""

    def __init__(self, state: str | None = None, group_name: str | None = None) -> None:
        self._state = state
        self._group_name = group_name

    @property
    def name(self) -> str | None:
        if self._state is None:
            return None
        if self._group_name:
            return f"{self._group_name}:{self._state}"
        return self._state

    def __set_name__(self, owner: type[Any], name: str) -> None:
        self._group_name = owner.__name__
        if self._state is None:
            self._state = name

    def __str__(self) -> str:
        return self.name or ""

    def __repr__(self) -> str:
        return f"State({self.name!r})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, State):
            return self.name == other.name
        if isinstance(other, str):
            return self.name == other
        return False

    def __hash__(self) -> int:
        return hash(self.name)


class StatesGroup:
    """Base class for grouping related conversation states cleanly."""

    @classmethod
    def all_states(cls) -> tuple[State, ...]:
        return tuple(v for v in vars(cls).values() if isinstance(v, State))


@dataclass(frozen=True, slots=True)
class StorageKey:
    """Uniquely identifies a user's conversation state in a chat."""

    bot_id: int | None
    chat_id: int
    user_id: int


class BaseStorage(ABC):
    """Pluggable storage interface for FSM state and user data (Memory, Redis, SQLite...)."""

    @abstractmethod
    async def get_state(self, key: StorageKey) -> str | None: ...

    @abstractmethod
    async def set_state(self, key: StorageKey, state: str | None) -> None: ...

    @abstractmethod
    async def get_data(self, key: StorageKey) -> dict[str, Any]: ...

    @abstractmethod
    async def set_data(self, key: StorageKey, data: dict[str, Any]) -> None: ...

    async def update_data(self, key: StorageKey, **kwargs: Any) -> dict[str, Any]:
        current = await self.get_data(key)
        current.update(kwargs)
        await self.set_data(key, current)
        return current

    async def clear(self, key: StorageKey) -> None:
        await self.set_state(key, None)
        await self.set_data(key, {})

    async def close(self) -> None:
        return None


class MemoryStorage(BaseStorage):
    """Fast in-memory FSM storage (ideal for development and single-process bots)."""

    def __init__(self) -> None:
        self._states: dict[StorageKey, str | None] = {}
        self._data: dict[StorageKey, dict[str, Any]] = {}

    async def get_state(self, key: StorageKey) -> str | None:
        return self._states.get(key)

    async def set_state(self, key: StorageKey, state: str | None) -> None:
        if state is None:
            self._states.pop(key, None)
        else:
            self._states[key] = state

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        return dict(self._data.get(key, {}))

    async def set_data(self, key: StorageKey, data: dict[str, Any]) -> None:
        if not data:
            self._data.pop(key, None)
        else:
            self._data[key] = dict(data)


class FSMContext:
    """Ergonomic per-update FSM helper injected automatically into handlers."""

    def __init__(self, storage: BaseStorage, key: StorageKey) -> None:
        self.storage = storage
        self.key = key

    async def get_state(self) -> str | None:
        return await self.storage.get_state(self.key)

    async def set_state(self, state: State | str | None) -> None:
        state_name = state.name if isinstance(state, State) else state
        await self.storage.set_state(self.key, state_name)

    async def get_data(self) -> dict[str, Any]:
        return await self.storage.get_data(self.key)

    async def set_data(self, data: dict[str, Any]) -> None:
        await self.storage.set_data(self.key, data)

    async def update_data(self, **kwargs: Any) -> dict[str, Any]:
        return await self.storage.update_data(self.key, **kwargs)

    async def clear(self) -> None:
        await self.storage.clear(self.key)
