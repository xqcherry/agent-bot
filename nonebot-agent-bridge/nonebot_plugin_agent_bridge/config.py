from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class BridgeConfig:
    agent_core_ws_url: str = "ws://127.0.0.1:8765"
    group_prefixes: tuple[str, ...] = ("/", "-")
    allow_private: bool = True
    allow_groups: tuple[str, ...] = ()
    superusers: tuple[str, ...] = ()


def load_bridge_config(source: Any | None) -> BridgeConfig:
    if source is None:
        return BridgeConfig()
    defaults = BridgeConfig()
    return BridgeConfig(
        agent_core_ws_url=str(getattr(source, "agent_core_ws_url", defaults.agent_core_ws_url)),
        group_prefixes=_tuple_value(getattr(source, "group_prefixes", defaults.group_prefixes), defaults.group_prefixes),
        allow_private=_bool_value(getattr(source, "allow_private", defaults.allow_private)),
        allow_groups=_tuple_value(getattr(source, "allow_groups", defaults.allow_groups), defaults.allow_groups),
        superusers=_tuple_value(getattr(source, "superusers", defaults.superusers), defaults.superusers),
    )


def _tuple_value(value: Any, default: tuple[str, ...]) -> tuple[str, ...]:
    if value is None:
        return default
    if isinstance(value, str):
        if not value.strip():
            return ()
        return tuple(item.strip() for item in value.replace(",", " ").split() if item.strip())
    if isinstance(value, (list, tuple, set, frozenset)):
        return tuple(str(item).strip() for item in value if str(item).strip())
    return default


def _bool_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() not in {"0", "false", "no", "off", ""}
    return bool(value)
