from __future__ import annotations

from typing import Any

from .tool_registry import ToolRegistry, default_registry


class BridgeMcpServer:
    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self.registry = registry or default_registry

    async def handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        method = request.get("method")
        request_id = request.get("id")
        try:
            if method == "tools/list":
                result = {"tools": self.registry.list_tools()}
            elif method == "tools/call":
                params = request.get("params", {})
                result = await self.registry.call_tool(str(params.get("name")), dict(params.get("arguments", {})))
            else:
                raise ValueError(f"unsupported method: {method}")
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32000, "message": str(exc)}}
