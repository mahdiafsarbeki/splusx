"""Zero-dependency persistent SQLite FSM storage (async via asyncio.to_thread)."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from pathlib import Path
from typing import Any

from splusx.runtime.fsm import BaseStorage, StorageKey


class SQLiteStorage(BaseStorage):
    """Persistent FSM storage backed by Python's built-in sqlite3 in WAL mode."""

    def __init__(self, path: str | Path = "splusx_fsm.sqlite3") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._lock = asyncio.Lock()
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL;")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS fsm_records (
                bot_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                state TEXT,
                data TEXT NOT NULL DEFAULT '{}',
                PRIMARY KEY (bot_id, chat_id, user_id)
            )
            """
        )
        self._conn.commit()

    @staticmethod
    def _key_tuple(key: StorageKey) -> tuple[int, int, int]:
        return (key.bot_id or 0, key.chat_id, key.user_id)

    def _get_row_sync(self, key: StorageKey) -> tuple[str | None, dict[str, Any]]:
        cur = self._conn.execute(
            "SELECT state, data FROM fsm_records WHERE bot_id=? AND chat_id=? AND user_id=?",
            self._key_tuple(key),
        )
        row = cur.fetchone()
        if row is None:
            return None, {}
        return row[0], json.loads(row[1]) if row[1] else {}

    def _upsert_sync(self, key: StorageKey, state: str | None, data: dict[str, Any]) -> None:
        if state is None and not data:
            self._conn.execute(
                "DELETE FROM fsm_records WHERE bot_id=? AND chat_id=? AND user_id=?",
                self._key_tuple(key),
            )
        else:
            self._conn.execute(
                """
                INSERT INTO fsm_records (bot_id, chat_id, user_id, state, data)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(bot_id, chat_id, user_id) DO UPDATE SET
                    state=excluded.state,
                    data=excluded.data
                """,
                (*self._key_tuple(key), state, json.dumps(data, ensure_ascii=False)),
            )
        self._conn.commit()

    async def get_state(self, key: StorageKey) -> str | None:
        async with self._lock:
            state, _ = await asyncio.to_thread(self._get_row_sync, key)
            return state

    async def set_state(self, key: StorageKey, state: str | None) -> None:
        async with self._lock:
            _, data = await asyncio.to_thread(self._get_row_sync, key)
            await asyncio.to_thread(self._upsert_sync, key, state, data)

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        async with self._lock:
            _, data = await asyncio.to_thread(self._get_row_sync, key)
            return data

    async def set_data(self, key: StorageKey, data: dict[str, Any]) -> None:
        async with self._lock:
            state, _ = await asyncio.to_thread(self._get_row_sync, key)
            await asyncio.to_thread(self._upsert_sync, key, state, dict(data))

    async def clear(self, key: StorageKey) -> None:
        async with self._lock:
            await asyncio.to_thread(self._upsert_sync, key, None, {})

    async def close(self) -> None:
        async with self._lock:
            await asyncio.to_thread(self._conn.close)
