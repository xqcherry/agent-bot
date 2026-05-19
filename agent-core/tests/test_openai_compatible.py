import unittest

from agent_core.llm.base import ToolCall
from agent_core.llm.openai_compatible import OpenAICompatibleProvider


class StubOpenAICompatibleProvider(OpenAICompatibleProvider):
    def __init__(self, response):
        super().__init__(api_key="test", base_url="https://example.test/v1", model="test-model")
        self.response = response

    def _complete(self, messages, tools):
        return self.response


class StubStreamingOpenAICompatibleProvider(OpenAICompatibleProvider):
    def __init__(self, events):
        super().__init__(api_key="test", base_url="https://example.test/v1", model="test-model", streaming=True)
        self.events = events

    def _stream_complete(self, messages, tools):
        return iter(self.events)


class OpenAICompatibleProviderTest(unittest.IsolatedAsyncioTestCase):
    async def test_provider_streams_text_content_as_delta(self):
        provider = StubOpenAICompatibleProvider(
            {"choices": [{"message": {"role": "assistant", "content": "hello"}}]}
        )

        chunks = [chunk async for chunk in provider.stream_chat([], [])]

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].delta, "hello")
        self.assertIsNone(chunks[0].tool_call)

    async def test_provider_parses_function_tool_calls(self):
        provider = StubOpenAICompatibleProvider(
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "weather.query",
                                        "arguments": "{\"city\":\"Shanghai\"}",
                                    },
                                }
                            ],
                        }
                    }
                ]
            }
        )

        chunks = [chunk async for chunk in provider.stream_chat([], [])]

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].tool_call, ToolCall(id="call_1", name="weather.query", arguments={"city": "Shanghai"}))

    async def test_provider_uses_empty_arguments_for_invalid_json_arguments(self):
        provider = StubOpenAICompatibleProvider(
            {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {"name": "weather.query", "arguments": "not-json"},
                                }
                            ],
                        }
                    }
                ]
            }
        )

        chunks = [chunk async for chunk in provider.stream_chat([], [])]

        self.assertEqual(chunks[0].tool_call, ToolCall(id="call_1", name="weather.query", arguments={}))

    async def test_provider_parses_streaming_tool_call_argument_deltas(self):
        provider = StubStreamingOpenAICompatibleProvider(
            [
                {"choices": [{"delta": {"content": "checking "}}]},
                {
                    "choices": [
                        {
                            "delta": {
                                "tool_calls": [
                                    {
                                        "index": 0,
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {"name": "weather.query", "arguments": "{\"city\""},
                                    }
                                ]
                            }
                        }
                    ]
                },
                {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": ":\"Shanghai\"}"}}]}}]},
            ]
        )

        chunks = [chunk async for chunk in provider.stream_chat([], [])]

        self.assertEqual(chunks[0].delta, "checking ")
        self.assertEqual(chunks[1].tool_call, ToolCall(id="call_1", name="weather.query", arguments={"city": "Shanghai"}))


if __name__ == "__main__":
    unittest.main()
