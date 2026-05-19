from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any, Awaitable, Callable


ToolHandler = Callable[[dict[str, Any]], Any | Awaitable[Any]]


@dataclass(slots=True)
class RegisteredTool:
    name: str
    description: str
    input_schema: dict[str, Any]
    risk: str
    handler: ToolHandler


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register_agent_tool(
        self,
        *,
        name: str,
        description: str,
        input_schema: dict[str, Any],
        risk: str,
        handler: ToolHandler,
    ) -> None:
        if risk not in {"read", "reply", "dangerous"}:
            raise ValueError(f"unsupported risk level: {risk}")
        self._tools[name] = RegisteredTool(name, description, input_schema, risk, handler)

    def list_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.input_schema,
                "risk": tool.risk,
            }
            for tool in self._tools.values()
        ]

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"tool not found: {name}")
        self._validate(tool.input_schema, arguments)
        result = tool.handler(arguments)
        if inspect.isawaitable(result):
            return await result
        return result

    def _validate(self, schema: dict[str, Any], arguments: dict[str, Any]) -> None:
        if schema.get("type") != "object":
            return
        missing = [name for name in schema.get("required", []) if name not in arguments]
        if missing:
            raise ValueError(f"missing required input: {', '.join(missing)}")


default_registry = ToolRegistry()


def register_agent_tool(
    *,
    name: str,
    description: str,
    input_schema: dict[str, Any],
    risk: str,
    handler: ToolHandler,
) -> None:
    default_registry.register_agent_tool(
        name=name,
        description=description,
        input_schema=input_schema,
        risk=risk,
        handler=handler,
    )
