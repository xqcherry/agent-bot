from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import AsyncIterator

from .messages import ChatMessage


@dataclass(slots=True)
class SessionState:
    session_key: str
    messages: list[ChatMessage] = field(default_factory=list)
    passive_context: list[ChatMessage] = field(default_factory=list)


class SessionManager:
    def __init__(self, storage: object | None = None) -> None:
        self.storage = storage
        self._sessions: dict[str, SessionState] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._guard = asyncio.Lock()

    def get(self, session_key: str) -> SessionState:
        if session_key not in self._sessions:
            session = SessionState(session_key=session_key)
            if self.storage is not None:
                session.messages.extend(self.storage.load(session_key, "active"))
                session.passive_context.extend(self.storage.load(session_key, "passive"))
            self._sessions[session_key] = session
        return self._sessions[session_key]

    async def append(self, session_key: str, message: ChatMessage, *, passive: bool = False) -> None:
        session = self.get(session_key)
        if passive:
            session.passive_context.append(message)
            bucket = "passive"
        else:
            session.messages.append(message)
            bucket = "active"
        if self.storage is not None:
            await asyncio.to_thread(self.storage.append, session_key, message, bucket)

    @asynccontextmanager
    async def turn_lock(self, session_key: str) -> AsyncIterator[None]:
        async with self._guard:
            lock = self._locks.setdefault(session_key, asyncio.Lock())
        async with lock:
            yield
