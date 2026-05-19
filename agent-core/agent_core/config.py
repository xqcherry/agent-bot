from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AgentCoreConfig:
    host: str = "127.0.0.1"
    port: int = 8765
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    system_prompt: str = "You are a helpful chat agent connected to NoneBot tools."
    sqlite_path: str = "agent-core.sqlite3"
    mcp_ws_url: str = ""
    max_tool_rounds: int = 4
    turn_timeout_seconds: float | None = 120.0
    tool_timeout_seconds: float | None = 30.0
    mcp_timeout_seconds: float = 30.0
    superusers: tuple[str, ...] = ()

    @classmethod
    def load(cls, path: str | None = None) -> "AgentCoreConfig":
        data = {}
        if path and Path(path).exists():
            data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        core = data.get("agent_core", data)
        return cls(
            host=str(core.get("host", os.getenv("AGENT_CORE_HOST", cls.host))),
            port=int(core.get("port", os.getenv("AGENT_CORE_PORT", cls.port))),
            openai_api_key=str(core.get("openai_api_key", os.getenv("OPENAI_API_KEY", ""))),
            openai_base_url=str(core.get("openai_base_url", os.getenv("OPENAI_BASE_URL", cls.openai_base_url))),
            openai_model=str(core.get("openai_model", os.getenv("OPENAI_MODEL", cls.openai_model))),
            system_prompt=str(core.get("system_prompt", cls.system_prompt)),
            sqlite_path=str(core.get("sqlite_path", os.getenv("AGENT_CORE_SQLITE_PATH", cls.sqlite_path))),
            mcp_ws_url=str(core.get("mcp_ws_url", os.getenv("AGENT_CORE_MCP_WS_URL", ""))),
            max_tool_rounds=int(core.get("max_tool_rounds", os.getenv("AGENT_CORE_MAX_TOOL_ROUNDS", cls.max_tool_rounds))),
            turn_timeout_seconds=_optional_float(core.get("turn_timeout_seconds", os.getenv("AGENT_CORE_TURN_TIMEOUT_SECONDS", cls.turn_timeout_seconds))),
            tool_timeout_seconds=_optional_float(core.get("tool_timeout_seconds", os.getenv("AGENT_CORE_TOOL_TIMEOUT_SECONDS", cls.tool_timeout_seconds))),
            mcp_timeout_seconds=float(core.get("mcp_timeout_seconds", os.getenv("AGENT_CORE_MCP_TIMEOUT_SECONDS", cls.mcp_timeout_seconds))),
            superusers=tuple(str(item) for item in core.get("superusers", ())),
        )


def _optional_float(value: object) -> float | None:
    if value is None or value == "":
        return None
    return float(value)
