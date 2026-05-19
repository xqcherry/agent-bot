import unittest

import nonebot_plugin_agent_bridge
from nonebot_plugin_agent_bridge.config import BridgeConfig
from nonebot_plugin_agent_bridge.nonebot_runtime import handle_nonebot_message


class FakeBot:
    self_id = "10000"


class FakeEvent:
    def __init__(self, payload, *, dump_method="model_dump"):
        self.payload = payload
        self.dump_method = dump_method

    def model_dump(self):
        if self.dump_method != "model_dump":
            raise AttributeError
        return self.payload

    def dict(self):
        return self.payload


class FakeMatcher:
    def __init__(self):
        self.replies = []

    async def send(self, text):
        self.replies.append(text)


class FakeClient:
    def __init__(self, responses):
        self.responses = responses
        self.events = []

    async def send_event(self, event):
        self.events.append(event.model_dump())
        for response in self.responses:
            yield response


class NoneBotRuntimeTest(unittest.IsolatedAsyncioTestCase):
    def test_import_without_nonebot_environment_does_not_fail(self):
        self.assertIn("register_agent_tool", nonebot_plugin_agent_bridge.__all__)

    async def test_private_message_sends_event_to_core_and_replies_final_message(self):
        client = FakeClient([{"type": "assistant_delta", "text": "he"}, {"type": "assistant_message", "text": "hello back"}])
        matcher = FakeMatcher()

        await handle_nonebot_message(
            bot=FakeBot(),
            event=FakeEvent({"message_type": "private", "user_id": 42, "message": "hello", "message_id": 9}),
            matcher=matcher,
            config=BridgeConfig(),
            client=client,
        )

        self.assertEqual(client.events[0]["session_key"], "private:42")
        self.assertEqual(client.events[0]["text"], "hello")
        self.assertEqual(matcher.replies, ["hello back"])

    async def test_group_prefix_and_mention_trigger_but_plain_group_is_passive_without_reply(self):
        prefix_client = FakeClient([{"type": "assistant_message", "text": "prefixed"}])
        mention_client = FakeClient([{"type": "assistant_message", "text": "mentioned"}])
        passive_client = FakeClient([{"type": "assistant_message", "text": "should not send"}])
        prefix_matcher = FakeMatcher()
        mention_matcher = FakeMatcher()
        passive_matcher = FakeMatcher()

        await handle_nonebot_message(
            bot=FakeBot(),
            event=FakeEvent({"message_type": "group", "group_id": 123, "user_id": 456, "message": "/summary", "message_id": 1}),
            matcher=prefix_matcher,
            config=BridgeConfig(),
            client=prefix_client,
        )
        await handle_nonebot_message(
            bot=FakeBot(),
            event=FakeEvent(
                {
                    "message_type": "group",
                    "group_id": 123,
                    "user_id": 456,
                    "message": [{"type": "at", "data": {"qq": "10000"}}, {"type": "text", "data": {"text": " help"}}],
                    "message_id": 2,
                }
            ),
            matcher=mention_matcher,
            config=BridgeConfig(),
            client=mention_client,
        )
        await handle_nonebot_message(
            bot=FakeBot(),
            event=FakeEvent({"message_type": "group", "group_id": 123, "user_id": 456, "message": "background", "message_id": 3}),
            matcher=passive_matcher,
            config=BridgeConfig(),
            client=passive_client,
        )

        self.assertEqual(prefix_client.events[0]["type"], "message")
        self.assertEqual(prefix_client.events[0]["text"], "summary")
        self.assertEqual(prefix_matcher.replies, ["prefixed"])
        self.assertEqual(mention_client.events[0]["type"], "message")
        self.assertEqual(mention_client.events[0]["text"], "help")
        self.assertEqual(mention_matcher.replies, ["mentioned"])
        self.assertEqual(passive_client.events[0]["type"], "passive_context")
        self.assertEqual(passive_matcher.replies, [])

    async def test_core_error_sends_short_friendly_error(self):
        client = FakeClient([{"type": "error", "error_message": "boom"}])
        matcher = FakeMatcher()

        await handle_nonebot_message(
            bot=FakeBot(),
            event=FakeEvent({"message_type": "private", "user_id": 42, "message": "hello", "message_id": 9}, dump_method="dict"),
            matcher=matcher,
            config=BridgeConfig(),
            client=client,
        )

        self.assertEqual(matcher.replies, ["Agent Core 暂时无法处理这条消息，请稍后再试。"])

    async def test_permission_policy_blocks_disallowed_private_message(self):
        client = FakeClient([{"type": "assistant_message", "text": "blocked"}])
        matcher = FakeMatcher()

        await handle_nonebot_message(
            bot=FakeBot(),
            event=FakeEvent({"message_type": "private", "user_id": 42, "message": "hello", "message_id": 9}),
            matcher=matcher,
            config=BridgeConfig(allow_private=False),
            client=client,
        )

        self.assertEqual(client.events, [])
        self.assertEqual(matcher.replies, [])


if __name__ == "__main__":
    unittest.main()
