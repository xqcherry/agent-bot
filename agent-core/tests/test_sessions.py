import unittest

from agent_core.messages import ChatMessage
from agent_core.sessions import SessionManager


class SessionManagerTest(unittest.IsolatedAsyncioTestCase):
    async def test_session_manager_serializes_same_session_turns(self):
        manager = SessionManager()
        order: list[str] = []

        async def run_turn(label: str) -> str:
            async with manager.turn_lock("private:1"):
                order.append(f"start:{label}")
                await manager.append("private:1", ChatMessage(role="user", content=label))
                order.append(f"end:{label}")
                return label

        await asyncio_gather(run_turn("a"), run_turn("b"))

        self.assertIn(order, (["start:a", "end:a", "start:b", "end:b"], ["start:b", "end:b", "start:a", "end:a"]))
        self.assertIn([message.content for message in manager.get("private:1").messages], (["a", "b"], ["b", "a"]))


async def asyncio_gather(*coroutines):
    import asyncio

    return await asyncio.gather(*coroutines)


if __name__ == "__main__":
    unittest.main()
