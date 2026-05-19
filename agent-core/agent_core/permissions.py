from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolPermissionPolicy:
    superusers: set[str] = field(default_factory=set)

    def can_call_tool(self, *, risk: str, context: dict[str, Any] | None = None) -> bool:
        if risk in {"read", "reply"}:
            return True
        context = context or {}
        return str(context.get("user_id", "")) in self.superusers
