import json
import unittest

from agent_core.mcp.client import McpClient


class FakeConnection:
    def __init__(self):
        self.requests = []
        self.responses = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return None

    async def send(self, payload):
        request = json.loads(payload)
        self.requests.append(request)
        if request["method"] == "tools/list":
            self.responses.append(
                {
                    "jsonrpc": "2.0",
                    "id": request["id"],
                    "result": {
                        "tools": [
                            {
                                "name": "weather.query",
                                "description": "Query weather",
                                "inputSchema": {"type": "object"},
                                "risk": "read",
                            }
                        ]
                    },
                }
            )
        elif request["method"] == "tools/call":
            self.responses.append(
                {
                    "jsonrpc": "2.0",
                    "id": request["id"],
                    "result": {"city": request["params"]["arguments"]["city"], "weather": "sunny"},
                }
            )

    async def recv(self):
        return json.dumps(self.responses.pop(0))


class FakeErrorConnection(FakeConnection):
    async def send(self, payload):
        request = json.loads(payload)
        self.requests.append(request)
        self.responses.append({"jsonrpc": "2.0", "id": request["id"], "error": {"code": -32000, "message": "tool failed"}})


class McpClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_mcp_client_lists_and_calls_tools_over_websocket_json_rpc(self):
        connection = FakeConnection()
        client = McpClient("ws://bridge.test", connector=lambda url: connection)

        tools = await client.list_tools()
        result = await client.call_tool("weather.query", {"city": "Shanghai"})

        self.assertEqual(tools[0]["name"], "weather.query")
        self.assertEqual(result, {"ok": True, "result": {"city": "Shanghai", "weather": "sunny"}})
        self.assertEqual([request["method"] for request in connection.requests], ["tools/list", "tools/call"])

    async def test_mcp_client_returns_structured_error_for_json_rpc_error(self):
        client = McpClient("ws://bridge.test", connector=lambda url: FakeErrorConnection())

        result = await client.call_tool("weather.query", {})

        self.assertEqual(result["ok"], False)
        self.assertEqual(result["error_code"], "mcp_error")
        self.assertIn("tool failed", result["error_message"])


if __name__ == "__main__":
    unittest.main()
