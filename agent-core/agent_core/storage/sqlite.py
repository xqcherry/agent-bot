from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from agent_core.messages import ChatMessage


MessageBucket = Literal["active", "passive"]


class SQLiteSessionStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if self.path.parent:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def load(self, session_key: str, bucket: MessageBucket) -> list[ChatMessage]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT role, content, name, tool_call_id, tool_calls
                FROM session_messages
                WHERE session_key = ? AND bucket = ?
                ORDER BY id ASC
                """,
                (session_key, bucket),
            ).fetchall()
        return [
            ChatMessage(
                role=row["role"],
                content=row["content"],
                name=row["name"],
                tool_call_id=row["tool_call_id"],
                tool_calls=self._decode_tool_calls(row["tool_calls"]),
            )
            for row in rows
        ]

    def append(self, session_key: str, message: ChatMessage, bucket: MessageBucket) -> None:
        import json

        with closing(self._connect()) as connection:
            connection.execute(
                """
                INSERT INTO session_messages(session_key, bucket, role, content, name, tool_call_id, tool_calls)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_key,
                    bucket,
                    message.role,
                    message.content,
                    message.name,
                    message.tool_call_id,
                    json.dumps(message.tool_calls, ensure_ascii=False) if message.tool_calls is not None else None,
                ),
            )
            connection.commit()

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS session_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_key TEXT NOT NULL,
                    bucket TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    name TEXT,
                    tool_call_id TEXT,
                    tool_calls TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_session_messages_key_bucket ON session_messages(session_key, bucket, id)")
            connection.commit()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _decode_tool_calls(self, payload: str | None) -> list[dict] | None:
        import json

        if payload is None:
            return None
        decoded = json.loads(payload)
        return decoded if isinstance(decoded, list) else None
