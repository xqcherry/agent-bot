from __future__ import annotations

import json
import asyncio
from typing import AsyncIterator

from .context import ContextManager
from .llm.base import LLMProvider, ToolCall
from .messages import ChatMessage
from .protocol import AgentEvent, AgentResponseEvent, AssistantDeltaEvent, AssistantMessageEvent, ErrorEvent, ToolResultEvent, ToolStartEvent
from .sessions import SessionManager
from .tools.runtime import ToolRuntime


class AgentRuntime:
    def __init__(
        self,
        llm: LLMProvider,
        sessions: SessionManager,
        context: ContextManager,
        tools: ToolRuntime,
        *,
        max_tool_rounds: int = 4,
        turn_timeout_seconds: float | None = None,
    ) -> None:
        self.llm = llm
        self.sessions = sessions
        self.context = context
        self.tools = tools
        self.max_tool_rounds = max_tool_rounds
        self.turn_timeout_seconds = turn_timeout_seconds

    async def run_turn(self, event: AgentEvent) -> AsyncIterator[AgentResponseEvent]:
        if event.type == "passive_context":
            await self.sessions.append(event.session_key, ChatMessage(role="user", content=event.text), passive=True)
            return

        try:
            if self.turn_timeout_seconds is None:
                async for response in self._run_active_turn(event):
                    yield response
            else:
                async with asyncio.timeout(self.turn_timeout_seconds):
                    async for response in self._run_active_turn(event):
                        yield response
        except TimeoutError:
            yield ErrorEvent(event_id=event.event_id, error_code="turn_timeout", error_message=f"Turn timed out: {event.session_key}")

    async def _run_active_turn(self, event: AgentEvent) -> AsyncIterator[AgentResponseEvent]:
        async with self.sessions.turn_lock(event.session_key):
            user_message = ChatMessage(role="user", content=event.text)
            session = self.sessions.get(event.session_key)
            messages = self.context.build(session, user_message)
            await self.sessions.append(event.session_key, user_message)

            final_text = ""
            reached_tool_limit = False
            for _ in range(self.max_tool_rounds):
                tool_calls: list[ToolCall] = []
                assistant_text = ""
                async for chunk in self.llm.stream_chat(messages, self.tools.list_tools()):
                    if chunk.tool_call is not None:
                        tool_calls.append(chunk.tool_call)
                        continue
                    if chunk.delta:
                        assistant_text += chunk.delta
                        final_text += chunk.delta
                        yield AssistantDeltaEvent(event_id=event.event_id, text=chunk.delta)

                if not tool_calls:
                    break

                assistant_tool_message = ChatMessage(
                    role="assistant",
                    content=assistant_text,
                    tool_calls=[self._tool_call_to_message(tool_call) for tool_call in tool_calls],
                )
                messages.append(assistant_tool_message)
                await self.sessions.append(event.session_key, assistant_tool_message)

                for tool_call in tool_calls:
                    yield ToolStartEvent(event_id=event.event_id, tool=tool_call.name)
                    result = await self.tools.call_tool(
                        tool_call.name,
                        tool_call.arguments,
                        context={"event_id": event.event_id, "session_key": event.session_key, "user_id": event.user_id, "group_id": event.group_id},
                    )
                    yield ToolResultEvent(
                        event_id=event.event_id,
                        tool=tool_call.name,
                        ok=bool(result.get("ok")),
                        result=result.get("result"),
                        error_code=result.get("error_code"),
                        error_message=result.get("error_message"),
                    )
                    tool_message = ChatMessage(
                        role="tool",
                        name=tool_call.name,
                        tool_call_id=tool_call.id,
                        content=json.dumps(result, ensure_ascii=False),
                    )
                    messages.append(tool_message)
                    await self.sessions.append(event.session_key, tool_message)
            else:
                reached_tool_limit = True

            if reached_tool_limit:
                final_text = "Tool round limit reached before final response."
            await self.sessions.append(event.session_key, ChatMessage(role="assistant", content=final_text))
            yield AssistantMessageEvent(event_id=event.event_id, text=final_text)

    def _tool_call_to_message(self, tool_call: ToolCall) -> dict[str, object]:
        return {
            "id": tool_call.id,
            "type": "function",
            "function": {
                "name": tool_call.name,
                "arguments": json.dumps(tool_call.arguments, ensure_ascii=False),
            },
        }
