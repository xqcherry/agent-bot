import unittest

from nonebot_plugin_agent_bridge.event_mapper import map_event


class EventMapperTest(unittest.TestCase):
    def test_private_message_maps_to_private_session_and_triggers(self):
        mapped = map_event(
            {
                "message_type": "private",
                "user_id": 42,
                "message": "hello",
                "message_id": 9,
            },
            bot_id="10000",
        )

        self.assertIsNotNone(mapped)
        self.assertEqual(mapped.session_key, "private:42")
        self.assertEqual(mapped.trigger.mode, "private")
        self.assertEqual(mapped.text, "hello")

    def test_group_prefix_message_maps_to_group_user_session(self):
        mapped = map_event(
            {
                "message_type": "group",
                "group_id": 123,
                "user_id": 456,
                "message": "/summary",
                "message_id": 9,
            },
            bot_id="10000",
        )

        self.assertIsNotNone(mapped)
        self.assertEqual(mapped.session_key, "group:123:user:456")
        self.assertEqual(mapped.text, "summary")
        self.assertEqual(mapped.trigger.mode, "prefix")

    def test_group_passive_context_does_not_trigger_reply(self):
        mapped = map_event(
            {
                "message_type": "group",
                "group_id": 123,
                "user_id": 456,
                "message": "background",
                "message_id": 10,
            },
            bot_id="10000",
        )

        self.assertIsNotNone(mapped)
        self.assertEqual(mapped.type, "passive_context")
        self.assertEqual(mapped.session_key, "group:123:user:456")


if __name__ == "__main__":
    unittest.main()
