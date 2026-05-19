import unittest

from nonebot_plugin_agent_bridge.tool_registry import ToolRegistry


class ToolRegistryTest(unittest.IsolatedAsyncioTestCase):
    async def test_tool_registry_exposes_registered_tool_and_calls_async_handler(self):
        registry = ToolRegistry()

        async def handler(args):
            return {"city": args["city"], "weather": "sunny"}

        registry.register_agent_tool(
            name="weather.query",
            description="Query weather",
            input_schema={"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
            risk="read",
            handler=handler,
        )

        tools = registry.list_tools()
        result = await registry.call_tool("weather.query", {"city": "Shanghai"})

        self.assertEqual(tools[0]["name"], "weather.query")
        self.assertEqual(result, {"city": "Shanghai", "weather": "sunny"})

    async def test_tool_registry_rejects_missing_required_input(self):
        registry = ToolRegistry()
        registry.register_agent_tool(
            name="weather.query",
            description="Query weather",
            input_schema={"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]},
            risk="read",
            handler=lambda args: args,
        )

        with self.assertRaisesRegex(ValueError, "city"):
            await registry.call_tool("weather.query", {})


if __name__ == "__main__":
    unittest.main()
