from __future__ import annotations

import asyncio
import json
import urllib.request
from typing import Any, AsyncIterator

from agent_core.messages import ChatMessage

from .base import AssistantChunk, LLMProvider, ToolCall


class OpenAICompatibleProvider(LLMProvider):
    def __init__(self, api_key: str, base_url: str, model: str, timeout: float = 60.0, streaming: bool = False) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.streaming = streaming

    async def stream_chat(self, messages: list[ChatMessage], tools: list[dict[str, Any]]) -> AsyncIterator[AssistantChunk]:
        if self.streaming:
            events = await asyncio.to_thread(lambda: list(self._stream_complete(messages, tools)))
            for chunk in self._parse_stream_events(events):
                yield chunk
            return

        response = await asyncio.to_thread(self._complete, messages, tools)
        message = response.get("choices", [{}])[0].get("message", {})
        content = message.get("content") or ""
        if content:
            yield AssistantChunk(delta=content)
        for tool_call in self._parse_tool_calls(message):
            yield AssistantChunk(tool_call=tool_call)

    def _complete(self, messages: list[ChatMessage], tools: list[dict[str, Any]]) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [message.model_dump() for message in messages],
        }
        if tools:
            payload["tools"] = [{"type": "function", "function": tool} for tool in tools]
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=data,
            method="POST",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _stream_complete(self, messages: list[ChatMessage], tools: list[dict[str, Any]]) -> Any:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [message.model_dump() for message in messages],
            "stream": True,
        }
        if tools:
            payload["tools"] = [{"type": "function", "function": tool} for tool in tools]
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=data,
            method="POST",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            for raw_line in response:
                line = raw_line.decode("utf-8").strip()
                if not line or not line.startswith("data:"):
                    continue
                payload_line = line.removeprefix("data:").strip()
                if payload_line == "[DONE]":
                    break
                yield json.loads(payload_line)

    def _parse_stream_events(self, events: list[dict[str, Any]]) -> list[AssistantChunk]:
        chunks: list[AssistantChunk] = []
        tool_calls: dict[int, dict[str, Any]] = {}
        for event in events:
            delta = event.get("choices", [{}])[0].get("delta", {})
            content = delta.get("content")
            if content:
                chunks.append(AssistantChunk(delta=content))
            for raw_call in delta.get("tool_calls") or []:
                index = int(raw_call.get("index", 0))
                current = tool_calls.setdefault(index, {"id": "", "name": "", "arguments": ""})
                if raw_call.get("id"):
                    current["id"] = raw_call["id"]
                function = raw_call.get("function") or {}
                if function.get("name"):
                    current["name"] = function["name"]
                if function.get("arguments"):
                    current["arguments"] += function["arguments"]
        for call in tool_calls.values():
            if call["name"]:
                chunks.append(ToolCall(id=call["id"] or call["name"], name=call["name"], arguments=self._parse_arguments(call["arguments"])))
        return [chunk if isinstance(chunk, AssistantChunk) else AssistantChunk(tool_call=chunk) for chunk in chunks]

    def _parse_tool_calls(self, message: dict[str, Any]) -> list[ToolCall]:
        parsed: list[ToolCall] = []
        for raw_call in message.get("tool_calls") or []:
            if raw_call.get("type") != "function":
                continue
            function = raw_call.get("function") or {}
            name = function.get("name")
            if not name:
                continue
            parsed.append(
                ToolCall(
                    id=str(raw_call.get("id") or name),
                    name=str(name),
                    arguments=self._parse_arguments(function.get("arguments")),
                )
            )
        return parsed

    def _parse_arguments(self, raw_arguments: Any) -> dict[str, Any]:
        if isinstance(raw_arguments, dict):
            return raw_arguments
        if not isinstance(raw_arguments, str) or not raw_arguments:
            return {}
        try:
            arguments = json.loads(raw_arguments)
        except json.JSONDecodeError:
            return {}
        return arguments if isinstance(arguments, dict) else {}
