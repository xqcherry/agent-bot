import unittest

from nonebot_plugin_agent_bridge.config import load_bridge_config


class DriverConfig:
    agent_core_ws_url = "ws://core.example/ws"
    group_prefixes = "/ - !"
    allow_private = "false"
    allow_groups = [123, "456"]
    superusers = "42, 99"


class ConfigTest(unittest.TestCase):
    def test_load_bridge_config_reads_plain_driver_attributes(self):
        config = load_bridge_config(DriverConfig())

        self.assertEqual(config.agent_core_ws_url, "ws://core.example/ws")
        self.assertEqual(config.group_prefixes, ("/", "-", "!"))
        self.assertFalse(config.allow_private)
        self.assertEqual(config.allow_groups, ("123", "456"))
        self.assertEqual(config.superusers, ("42", "99"))

    def test_load_bridge_config_uses_defaults_for_missing_source(self):
        config = load_bridge_config(None)

        self.assertEqual(config.agent_core_ws_url, "ws://127.0.0.1:8765")
        self.assertEqual(config.group_prefixes, ("/", "-"))
        self.assertTrue(config.allow_private)
        self.assertEqual(config.allow_groups, ())


if __name__ == "__main__":
    unittest.main()
