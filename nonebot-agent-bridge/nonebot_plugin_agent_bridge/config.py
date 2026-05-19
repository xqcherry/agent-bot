from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BridgeConfig:
    agent_core_ws_url: str = "ws://127.0.0.1:8765"
    group_prefixes: tuple[str, ...] = ("/", "-")
    allow_private: bool = True
    allow_groups: tuple[str, ...] = ()
    superusers: tuple[str, ...] = ()
