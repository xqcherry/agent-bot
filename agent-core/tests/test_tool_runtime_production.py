import asyncio
import unittest

from agent_core.audit import AuditLog
from agent_core.permissions import ToolPermissionPolicy
from agent_core.tools.runtime import ToolRuntime


class ToolRuntimeProductionTest(unittest.IsolatedAsyncioTestCase):
    async def test_dangerous_tool_is_denied_by_default_and_audited(self):
        audit = AuditLog()
        tools = ToolRuntime(permission_policy=ToolPermissionPolicy(), audit_log=audit)
        tools.register_local(
            "group.ban_user",
            "Ban user",
            {"type": "object"},
            lambda args: {"ok": "should not run"},
            risk="dangerous",
        )

        result = await tools.call_tool("group.ban_user", {}, context={"event_id": "evt_1", "session_key": "group:1:user:2", "user_id": "2"})

        self.assertEqual(result["ok"], False)
        self.assertEqual(result["error_code"], "permission_denied")
        self.assertEqual(audit.records[-1].tool, "group.ban_user")
        self.assertEqual(audit.records[-1].ok, False)
        self.assertEqual(audit.records[-1].error_code, "permission_denied")

    async def test_superuser_can_call_dangerous_tool(self):
        tools = ToolRuntime(permission_policy=ToolPermissionPolicy(superusers={"1"}))
        tools.register_local("group.ban_user", "Ban user", {"type": "object"}, lambda args: {"banned": True}, risk="dangerous")

        result = await tools.call_tool("group.ban_user", {}, context={"user_id": "1"})

        self.assertEqual(result, {"ok": True, "result": {"banned": True}})

    async def test_tool_runtime_returns_structured_timeout(self):
        async def slow_tool(args):
            await asyncio.sleep(1)
            return {"done": True}

        tools = ToolRuntime(default_timeout=0.01)
        tools.register_local("slow.tool", "Slow tool", {"type": "object"}, slow_tool)

        result = await tools.call_tool("slow.tool", {})

        self.assertEqual(result["ok"], False)
        self.assertEqual(result["error_code"], "tool_timeout")


if __name__ == "__main__":
    unittest.main()
