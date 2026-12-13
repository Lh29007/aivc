"""Mémoire persistante : conversations et journal des actions dans SQLite."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from jarvis.ai.base import ChatMessage

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages (conversation_id, id);
CREATE TABLE IF NOT EXISTS actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill TEXT NOT NULL,
    arguments TEXT NOT NULL,
    ok INTEGER NOT NULL,
    result TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        if str(self.db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def add(self, conversation_id: str, role: str, content: str) -> None:
        if role not in ("user", "assistant"):
            raise ValueError("Seuls les rôles user et assistant sont persistés.")
        self._conn.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (conversation_id, role, content, _now()),
        )
        self._conn.commit()

    def recent(self, conversation_id: str, limit: int) -> list[ChatMessage]:
        rows = self._conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT ?",
            (conversation_id, limit),
        ).fetchall()
        return [ChatMessage(role=r, content=c) for r, c in reversed(rows)]

    def log_action(self, skill: str, arguments: dict, ok: bool, result: str) -> None:
        self._conn.execute(
            "INSERT INTO actions (skill, arguments, ok, result, created_at) VALUES (?, ?, ?, ?, ?)",
            (skill, json.dumps(arguments, ensure_ascii=False), int(ok), result, _now()),
        )
        self._conn.commit()

    def actions(self, limit: int = 50) -> list[tuple[str, str, bool, str]]:
        rows = self._conn.execute(
            "SELECT skill, arguments, ok, result FROM actions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [(s, a, bool(ok), r) for s, a, ok, r in rows]

    def close(self) -> None:
        self._conn.close()
