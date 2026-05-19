import json
import unittest

from agent_core.app import handle_ws


class FakeWebSocket:
    def __init__(self, incoming):
        self.incoming = incoming
        self.sent = []

    def __aiter__(self):
        self._iter = iter(self.incoming)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration

    async def send(self, payload):
        self.sent.append(json.loads(payload))


class AppTest(unittest.IsolatedAsyncioTestCase):
    async def test_handle_ws_returns_error_event_for_invalid_json_payload(self):
        websocket = FakeWebSocket(["not-json"])

        await handle_ws(websocket, runtime=None)

        self.assertEqual(websocket.sent[0]["type"], "error")
        self.assertEqual(websocket.sent[0]["error_code"], "invalid_json")


if __name__ == "__main__":
    unittest.main()
