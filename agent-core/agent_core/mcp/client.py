from __future__ import annotations

import json
from itertools import count
from typing import Any


class McpClient:
    """Small JSON-RPC shaped MCP client facade.

    The first production transport can be plugged in behind this facade without
    changing AgentRuntime or ToolRuntime.
    """

    def __init__(self, url: str | None = None, *, connector: Any | None = None, timeout: float = 30.0) -> None:
        self.url = url
        self.connector = connector
        self.timeout = timeout
        self.connected = False
        self._ids = count(1)

    async def list_tools(self) -> list[dict[str, Any]]:
        if not self.url:
            return []
        response = await self._request("tools/list", {})
        if not response.get("ok"):
            return []
        result = response.get("result", {})
        tools = result.get("tools", []) if isinstance(result, dict) else []
        return tools if isinstance(tools, list) else []

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if not self.url:
            return {"ok": False, "error_code": "mcp_not_connected", "error_message": f"MCP tool unavailable: {name}"}
        return await self._request("tools/call", {"name": name, "arguments": arguments})

    async def _request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        request_id = next(self._ids)
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        try:
            async with self._connect() as websocket:
                self.connected = True
                await websocket.send(json.dumps(payload, ensure_ascii=False))
                raw = await websocket.recv()
            response = json.loads(raw)
        except Exception as exc:
            self.connected = False
            return {"ok": False, "error_code": "mcp_not_connected", "error_message": str(exc)}

        if response.get("error"):
            error = response["error"]
            return {"ok": False, "error_code": "mcp_error", "error_message": str(error.get("message", error))}
        return {"ok": True, "result": response.get("result")}

    def _connect(self) -> Any:
        if self.connector is not None:
            return self.connector(self.url)
        try:
            import websockets
        except ImportError as exc:
            raise RuntimeError("Install the 'websockets' package to connect to the Bridge MCP server.") from exc
        return websockets.connect(self.url)
