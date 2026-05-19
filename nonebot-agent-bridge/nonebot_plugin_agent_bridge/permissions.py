from __future__ import annotations

from .config import BridgeConfig


class PermissionPolicy:
    def __init__(self, config: BridgeConfig) -> None:
        self.config = config

    def can_trigger(self, *, message_type: str, user_id: str, group_id: str | None = None) -> bool:
        if message_type == "private":
            return self.config.allow_private
        if group_id is None:
            return False
        return not self.config.allow_groups or group_id in self.config.allow_groups

    def can_call_tool(self, *, risk: str, user_id: str, group_id: str | None = None) -> bool:
        if risk in {"read", "reply"}:
            return True
        return user_id in self.config.superusers
