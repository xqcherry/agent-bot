import unittest

from agent_core.protocol import AgentEvent, AssistantMessageEvent, ToolResultEvent


class ProtocolTest(unittest.TestCase):
    def test_message_event_accepts_transport_neutral_payload(self):
        event = AgentEvent.model_validate(
            {
                "type": "message",
                "event_id": "evt_001",
                "session_key": "group:123:user:456",
                "message_type": "group",
                "user_id": "456",
                "group_id": "123",
                "text": "/hello",
                "trigger": {"mode": "prefix", "value": "/"},
                "metadata": {"message_id": "789"},
            }
        )

        self.assertEqual(event.session_key, "group:123:user:456")
        self.assertEqual(event.trigger.mode, "prefix")
        self.assertEqual(event.metadata["message_id"], "789")

    def test_message_event_requires_group_id_for_group_messages(self):
        with self.assertRaises(ValueError):
            AgentEvent.model_validate(
                {
                    "type": "message",
                    "event_id": "evt_002",
                    "session_key": "group:missing:user:456",
                    "message_type": "group",
                    "user_id": "456",
                    "text": "hello",
                }
            )

    def test_response_events_are_serializable(self):
        message = AssistantMessageEvent(event_id="evt_001", text="done")
        result = ToolResultEvent(event_id="evt_001", tool="weather.query", ok=False, error_code="tool_error")

        self.assertEqual(message.model_dump(), {"type": "assistant_message", "event_id": "evt_001", "text": "done"})
        self.assertEqual(result.model_dump()["error_code"], "tool_error")


if __name__ == "__main__":
    unittest.main()
