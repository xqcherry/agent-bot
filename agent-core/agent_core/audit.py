from __future__ import annotations

from dataclasses import dataclass
from time import time
from typing import Any


@dataclass(slots=True)
class AuditRecord:
    event_id: str | None
    session_key: str | None
    user_id: str | None
    tool: str
    risk: str
    ok: bool
    latency_ms: float
    error_code: str | None = None


class AuditLog:
    def __init__(self) -> None:
        self.records: list[AuditRecord] = []

    def start(self) -> float:
        return time()

    def record(
        self,
        *,
        tool: str,
        risk: str,
        ok: bool,
        started_at: float,
        context: dict[str, Any] | None = None,
        error_code: str | None = None,
    ) -> None:
        context = context or {}
        self.records.append(
            AuditRecord(
                event_id=context.get("event_id"),
                session_key=context.get("session_key"),
                user_id=context.get("user_id"),
                tool=tool,
                risk=risk,
                ok=ok,
                latency_ms=(time() - started_at) * 1000,
                error_code=error_code,
            )
        )
