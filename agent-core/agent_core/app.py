from __future__ import annotations

import argparse
import asyncio
import json
import logging
from typing import Any

from .audit import AuditLog
from .config import AgentCoreConfig
from .context import ContextManager
from .llm.openai_compatible import OpenAICompatibleProvider
from .mcp.client import McpClient
from .permissions import ToolPermissionPolicy
from .protocol import AgentEvent, ErrorEvent
from .runtime import AgentRuntime
from .sessions import SessionManager
from .storage.sqlite import SQLiteSessionStore
from .tools.runtime import ToolRuntime

logger = logging.getLogger(__name__)


async def handle_ws(websocket: Any, runtime: AgentRuntime) -> None:
    async for raw in websocket:
        try:
            event = AgentEvent.model_validate(json.loads(raw))
        except json.JSONDecodeError as exc:
            await websocket.send(json.dumps(ErrorEvent(None, "invalid_json", str(exc)).model_dump(), ensure_ascii=False))
            continue
        except Exception as exc:
            await websocket.send(json.dumps(ErrorEvent(None, "invalid_event", str(exc)).model_dump(), ensure_ascii=False))
            continue

        try:
            async for response in runtime.run_turn(event):
                await websocket.send(json.dumps(response.model_dump(), ensure_ascii=False))
        except Exception as exc:
            logger.exception("agent turn failed")
            await websocket.send(json.dumps(ErrorEvent(event.event_id, "runtime_error", str(exc)).model_dump(), ensure_ascii=False))


async def serve(config: AgentCoreConfig) -> None:
    try:
        import websockets
    except ImportError as exc:
        raise RuntimeError("Install the 'websockets' package to run the WebSocket server.") from exc

    provider = OpenAICompatibleProvider(
        api_key=config.openai_api_key,
        base_url=config.openai_base_url,
        model=config.openai_model,
    )
    storage = SQLiteSessionStore(config.sqlite_path) if config.sqlite_path else None
    tools = ToolRuntime(
        permission_policy=ToolPermissionPolicy(superusers=set(config.superusers)),
        audit_log=AuditLog(),
        default_timeout=config.tool_timeout_seconds,
    )
    if config.mcp_ws_url:
        mcp_client = McpClient(config.mcp_ws_url, timeout=config.mcp_timeout_seconds)
        for tool in await mcp_client.list_tools():
            tools.register_mcp_tool(tool, mcp_client)

    runtime = AgentRuntime(
        provider,
        SessionManager(storage=storage),
        ContextManager(config.system_prompt),
        tools,
        max_tool_rounds=config.max_tool_rounds,
        turn_timeout_seconds=config.turn_timeout_seconds,
    )
    async with websockets.serve(lambda ws: handle_ws(ws, runtime), config.host, config.port):
        await asyncio.Future()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", help="Path to agent-core TOML config")
    args = parser.parse_args()
    asyncio.run(serve(AgentCoreConfig.load(args.config)))


if __name__ == "__main__":
    main()
