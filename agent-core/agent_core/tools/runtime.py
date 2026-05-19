from __future__ import annotations

import inspect
import asyncio
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from agent_core.audit import AuditLog
from agent_core.permissions import ToolPermissionPolicy


ToolHandler = Callable[[dict[str, Any]], Any | Awaitable[Any]]


@dataclass(slots=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: dict[str, Any]
    risk: str = "read"
    handler: ToolHandler | None = None


class ToolRuntime:
    def __init__(
        self,
        *,
        permission_policy: ToolPermissionPolicy | None = None,
        audit_log: AuditLog | None = None,
        default_timeout: float | None = None,
    ) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        self.permission_policy = permission_policy or ToolPermissionPolicy()
        self.audit_log = audit_log
        self.default_timeout = default_timeout

    def register_local(
        self,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        handler: ToolHandler,
        *,
        risk: str = "read",
    ) -> None:
        self._tools[name] = ToolDefinition(name, description, input_schema, risk, handler)

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.input_schema,
                "risk": tool.risk,
            }
            for tool in self._tools.values()
        ]

    def register_mcp_tool(self, tool: dict[str, Any], mcp_client: Any) -> None:
        name = str(tool["name"])
        input_schema = tool.get("inputSchema") or tool.get("parameters") or {"type": "object"}

        async def handler(args: dict[str, Any]) -> Any:
            result = await mcp_client.call_tool(name, args)
            if not result.get("ok"):
                raise RuntimeError(result.get("error_message", f"MCP tool failed: {name}"))
            return result.get("result")

        self.register_local(
            name,
            str(tool.get("description", "")),
            input_schema,
            handler,
            risk=str(tool.get("risk", "read")),
        )

    async def call_tool(self, name: str, arguments: dict[str, Any], *, context: dict[str, Any] | None = None) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None or tool.handler is None:
            return {"ok": False, "error_code": "tool_not_found", "error_message": f"Tool not found: {name}"}
        started_at = self.audit_log.start() if self.audit_log is not None else 0.0
        try:
            if not self.permission_policy.can_call_tool(risk=tool.risk, context=context):
                result = {"ok": False, "error_code": "permission_denied", "error_message": f"Permission denied for tool: {name}"}
                self._audit(tool, result, started_at, context)
                return result
            self._validate(tool.input_schema, arguments)
            result = tool.handler(arguments)
            if inspect.isawaitable(result):
                if self.default_timeout is None:
                    result = await result
                else:
                    result = await asyncio.wait_for(result, timeout=self.default_timeout)
            output = {"ok": True, "result": result}
            self._audit(tool, output, started_at, context)
            return output
        except asyncio.TimeoutError:
            result = {"ok": False, "error_code": "tool_timeout", "error_message": f"Tool timed out: {name}"}
            self._audit(tool, result, started_at, context)
            return result
        except PermissionError as exc:
            result = {"ok": False, "error_code": "permission_denied", "error_message": str(exc)}
            self._audit(tool, result, started_at, context)
            return result
        except Exception as exc:
            result = {"ok": False, "error_code": "tool_error", "error_message": str(exc)}
            self._audit(tool, result, started_at, context)
            return result

    def _validate(self, schema: dict[str, Any], arguments: dict[str, Any]) -> None:
        if schema.get("type") != "object":
            return
        required = schema.get("required", [])
        missing = [name for name in required if name not in arguments]
        if missing:
            raise ValueError(f"missing required input: {', '.join(missing)}")
        properties = schema.get("properties", {})
        for name, property_schema in properties.items():
            if name in arguments and "type" in property_schema:
                self._validate_type(name, arguments[name], property_schema["type"])

    def _validate_type(self, name: str, value: Any, expected: str) -> None:
        checks = {
            "string": lambda item: isinstance(item, str),
            "number": lambda item: isinstance(item, int | float) and not isinstance(item, bool),
            "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
            "boolean": lambda item: isinstance(item, bool),
            "object": lambda item: isinstance(item, dict),
            "array": lambda item: isinstance(item, list),
        }
        check = checks.get(expected)
        if check is not None and not check(value):
            raise ValueError(f"invalid input type for {name}: expected {expected}")

    def _audit(self, tool: ToolDefinition, result: dict[str, Any], started_at: float, context: dict[str, Any] | None) -> None:
        if self.audit_log is None:
            return
        self.audit_log.record(
            tool=tool.name,
            risk=tool.risk,
            ok=bool(result.get("ok")),
            started_at=started_at,
            context=context,
            error_code=result.get("error_code"),
        )
