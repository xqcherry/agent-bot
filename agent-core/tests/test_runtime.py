import unittest
import asyncio

from agent_core.context import ContextManager
from agent_core.llm.base import AssistantChunk, LLMProvider, ToolCall
from agent_core.protocol import AgentEvent
from agent_core.runtime import AgentRuntime
from agent_core.sessions import SessionManager
from agent_core.tools.runtime import ToolRuntime


class EchoProvider(LLMProvider):
    async def stream_chat(self, messages, tools):
        yield AssistantChunk(delta="echo: ")
        yield AssistantChunk(delta=messages[-1].content)


class ToolProvider(LLMProvider):
    def __init__(self):
        self.calls = 0

    async def stream_chat(self, messages, tools):
        self.calls += 1
        if self.calls == 1:
            yield AssistantChunk(tool_call=ToolCall(id="call_1", name="weather.query", arguments={"city": "Shanghai"}))
            return
        yield AssistantChunk(delta=f"tool says {messages[-1].content}")


class RecordingToolProvider(LLMProvider):
    def __init__(self):
        self.calls = 0
        self.seen_messages = []

    async def stream_chat(self, messages, tools):
        self.calls += 1
        self.seen_messages.append([message.model_dump() for message in messages])
        if self.calls == 1:
            yield AssistantChunk(tool_call=ToolCall(id="call_1", name="weather.query", arguments={"city": "Shanghai"}))
            return
        yield AssistantChunk(delta="final from tool")


class MissingToolThenFinalProvider(LLMProvider):
    def __init__(self):
        self.calls = 0
        self.seen_messages = []

    async def stream_chat(self, messages, tools):
        self.calls += 1
        self.seen_messages.append([message.model_dump() for message in messages])
        if self.calls == 1:
            yield AssistantChunk(tool_call=ToolCall(id="missing_1", name="missing.tool", arguments={"value": 1}))
            return
        yield AssistantChunk(delta="handled missing tool")


class InfiniteToolProvider(LLMProvider):
    async def stream_chat(self, messages, tools):
        yield AssistantChunk(tool_call=ToolCall(id="call_loop", name="loop.tool", arguments={}))


class SlowProvider(LLMProvider):
    async def stream_chat(self, messages, tools):
        await asyncio.sleep(1)
        yield AssistantChunk(delta="too late")


class RuntimeTest(unittest.IsolatedAsyncioTestCase):
    async def test_runtime_streams_assistant_delta_and_final_message(self):
        runtime = AgentRuntime(EchoProvider(), SessionManager(), ContextManager(), ToolRuntime())
        event = AgentEvent(
            event_id="evt_001",
            session_key="private:1",
            message_type="private",
            user_id="1",
            text="hello",
        )

        responses = [response async for response in runtime.run_turn(event)]

        self.assertEqual([response.type for response in responses], ["assistant_delta", "assistant_delta", "assistant_message"])
        self.assertEqual(responses[-1].text, "echo: hello")

    async def test_runtime_executes_tool_call_and_continues_to_final_reply(self):
        tools = ToolRuntime()
        tools.register_local(
            "weather.query",
            "Query weather",
            {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
            lambda args: {"forecast": f"sunny in {args['city']}"},
        )
        runtime = AgentRuntime(ToolProvider(), SessionManager(), ContextManager(), tools)
        event = AgentEvent(
            event_id="evt_002",
            session_key="private:1",
            message_type="private",
            user_id="1",
            text="weather",
        )

        responses = [response async for response in runtime.run_turn(event)]

        self.assertEqual(
            [response.type for response in responses],
            ["tool_start", "tool_result", "assistant_delta", "assistant_message"],
        )
        self.assertIs(responses[1].ok, True)
        self.assertIn("sunny in Shanghai", responses[-1].text)

    async def test_runtime_adds_assistant_tool_call_and_tool_result_to_next_model_request_and_session(self):
        tools = ToolRuntime()
        tools.register_local(
            "weather.query",
            "Query weather",
            {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
            lambda args: {"forecast": f"sunny in {args['city']}"},
        )
        provider = RecordingToolProvider()
        sessions = SessionManager()
        runtime = AgentRuntime(provider, sessions, ContextManager(), tools)
        event = AgentEvent(
            event_id="evt_003",
            session_key="private:1",
            message_type="private",
            user_id="1",
            text="weather",
        )

        responses = [response async for response in runtime.run_turn(event)]
        second_request = provider.seen_messages[1]
        session_messages = [message.model_dump() for message in sessions.get("private:1").messages]

        self.assertEqual(responses[-1].text, "final from tool")
        self.assertEqual(second_request[-2]["role"], "assistant")
        self.assertEqual(second_request[-2]["tool_calls"][0]["function"]["name"], "weather.query")
        self.assertEqual(second_request[-1]["role"], "tool")
        self.assertEqual(second_request[-1]["tool_call_id"], "call_1")
        self.assertEqual(session_messages[1]["role"], "assistant")
        self.assertEqual(session_messages[2]["role"], "tool")

    async def test_runtime_continues_after_tool_failure(self):
        provider = MissingToolThenFinalProvider()
        runtime = AgentRuntime(provider, SessionManager(), ContextManager(), ToolRuntime())
        event = AgentEvent(
            event_id="evt_004",
            session_key="private:1",
            message_type="private",
            user_id="1",
            text="missing",
        )

        responses = [response async for response in runtime.run_turn(event)]
        second_request = provider.seen_messages[1]

        self.assertEqual([response.type for response in responses], ["tool_start", "tool_result", "assistant_delta", "assistant_message"])
        self.assertIs(responses[1].ok, False)
        self.assertEqual(responses[1].error_code, "tool_not_found")
        self.assertEqual(second_request[-1]["role"], "tool")
        self.assertIn("tool_not_found", second_request[-1]["content"])
        self.assertEqual(responses[-1].text, "handled missing tool")

    async def test_runtime_stops_when_tool_round_limit_is_reached(self):
        tools = ToolRuntime()
        tools.register_local("loop.tool", "Loop forever", {"type": "object"}, lambda args: {"again": True})
        runtime = AgentRuntime(InfiniteToolProvider(), SessionManager(), ContextManager(), tools, max_tool_rounds=1)
        event = AgentEvent(
            event_id="evt_005",
            session_key="private:1",
            message_type="private",
            user_id="1",
            text="loop",
        )

        responses = [response async for response in runtime.run_turn(event)]

        self.assertEqual([response.type for response in responses], ["tool_start", "tool_result", "assistant_message"])
        self.assertEqual(responses[-1].text, "Tool round limit reached before final response.")

    async def test_runtime_emits_error_event_when_turn_times_out(self):
        runtime = AgentRuntime(SlowProvider(), SessionManager(), ContextManager(), ToolRuntime(), turn_timeout_seconds=0.01)
        event = AgentEvent(
            event_id="evt_006",
            session_key="private:1",
            message_type="private",
            user_id="1",
            text="slow",
        )

        responses = [response async for response in runtime.run_turn(event)]

        self.assertEqual(responses[-1].type, "error")
        self.assertEqual(responses[-1].error_code, "turn_timeout")


if __name__ == "__main__":
    unittest.main()
