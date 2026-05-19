from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, AsyncIterator

from agent_core.messages import ChatMessage


@dataclass(slots=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(slots=True)
class AssistantChunk:
    delta: str = ""
    tool_call: ToolCall | None = None


class LLMProvider(ABC):
    @abstractmethod
    async def stream_chat(self, messages: list[ChatMessage], tools: list[dict[str, Any]]) -> AsyncIterator[AssistantChunk]:
        raise NotImplementedError
