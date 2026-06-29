"""SQLite-backed memory store (async, via aiosqlite).

A single shared connection is used. aiosqlite serialises all operations onto one
background thread, so concurrent awaits are queued safely; WAL mode keeps reads
from blocking writes.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

import aiosqlite

from .models import StoredMessage
from .store import MemoryStore

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id    INTEGER NOT NULL,
    thread_id  INTEGER NOT NULL DEFAULT 0,
    user_id    INTEGER NOT NULL DEFAULT 0,
    username   TEXT,
    role       TEXT    NOT NULL,
    content    TEXT    NOT NULL,
    created_at TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_thread
    ON messages (chat_id, thread_id, id);

CREATE TABLE IF NOT EXISTS user_state (
    chat_id    INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    key        TEXT    NOT NULL,
    value      TEXT,
    updated_at TEXT    NOT NULL,
    PRIMARY KEY (chat_id, user_id, key)
);
"""


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteMemoryStore(MemoryStore):
    def __init__(self, path: str) -> None:
        self._path = path
        self._db: aiosqlite.Connection | None = None

    @property
    def _conn(self) -> aiosqlite.Connection:
        if self._db is None:
            raise RuntimeError("MemoryStore.init() must be called before use")
        return self._db

    async def init(self) -> None:
        directory = os.path.dirname(self._path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        self._db = await aiosqlite.connect(self._path)
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("PRAGMA journal_mode=WAL;")
        await self._db.execute("PRAGMA foreign_keys=ON;")
        await self._db.executescript(_SCHEMA)
        await self._db.commit()

    async def add_message(
        self,
        *,
        chat_id: int,
        thread_id: int,
        user_id: int,
        username: str | None,
        role: str,
        content: str,
    ) -> None:
        await self._conn.execute(
            "INSERT INTO messages "
            "(chat_id, thread_id, user_id, username, role, content, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (chat_id, thread_id, user_id, username, role, content, _utcnow()),
        )
        await self._conn.commit()

    async def add_turn(
        self,
        *,
        chat_id: int,
        thread_id: int,
        user_id: int,
        username: str | None,
        user_content: str,
        assistant_user_id: int,
        assistant_username: str | None,
        assistant_content: str,
    ) -> None:
        now = _utcnow()
        sql = (
            "INSERT INTO messages "
            "(chat_id, thread_id, user_id, username, role, content, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)"
        )
        try:
            await self._conn.execute(
                sql,
                (chat_id, thread_id, user_id, username, "user", user_content, now),
            )
            await self._conn.execute(
                sql,
                (
                    chat_id,
                    thread_id,
                    assistant_user_id,
                    assistant_username,
                    "assistant",
                    assistant_content,
                    now,
                ),
            )
            await self._conn.commit()
        except Exception:
            # Roll back so we never leave a half-written turn in the DB.
            await self._conn.rollback()
            raise

    async def get_recent(
        self, *, chat_id: int, thread_id: int, limit: int
    ) -> list[StoredMessage]:
        cursor = await self._conn.execute(
            "SELECT role, content, username, user_id, created_at "
            "FROM messages WHERE chat_id = ? AND thread_id = ? "
            "ORDER BY id DESC LIMIT ?",
            (chat_id, thread_id, limit),
        )
        rows = await cursor.fetchall()
        await cursor.close()
        # Fetched newest-first for the LIMIT; return oldest-first for prompting.
        return [
            StoredMessage(
                role=row["role"],
                content=row["content"],
                username=row["username"],
                user_id=row["user_id"],
                created_at=row["created_at"],
            )
            for row in reversed(rows)
        ]

    async def clear(self, *, chat_id: int, thread_id: int) -> int:
        cursor = await self._conn.execute(
            "DELETE FROM messages WHERE chat_id = ? AND thread_id = ?",
            (chat_id, thread_id),
        )
        await self._conn.commit()
        return cursor.rowcount

    async def get_state(self, *, chat_id: int, user_id: int) -> dict[str, str]:
        cursor = await self._conn.execute(
            "SELECT key, value FROM user_state WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id),
        )
        rows = await cursor.fetchall()
        await cursor.close()
        return {row["key"]: row["value"] for row in rows if row["value"] is not None}

    async def set_state(
        self, *, chat_id: int, user_id: int, key: str, value: str
    ) -> None:
        await self._conn.execute(
            "INSERT INTO user_state (chat_id, user_id, key, value, updated_at) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(chat_id, user_id, key) "
            "DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (chat_id, user_id, key, value, _utcnow()),
        )
        await self._conn.commit()

    async def aclose(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None
