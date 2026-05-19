import tempfile
import unittest
from pathlib import Path

from agent_core.messages import ChatMessage
from agent_core.sessions import SessionManager
from agent_core.storage.sqlite import SQLiteSessionStore


class SQLiteSessionStoreTest(unittest.IsolatedAsyncioTestCase):
    async def test_session_manager_restores_active_and_passive_messages_from_sqlite(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "sessions.db"
            first = SessionManager(storage=SQLiteSessionStore(db_path))
            await first.append("group:1:user:2", ChatMessage(role="user", content="active"))
            await first.append("group:1:user:2", ChatMessage(role="user", content="passive"), passive=True)

            second = SessionManager(storage=SQLiteSessionStore(db_path))
            restored = second.get("group:1:user:2")

            self.assertEqual([message.content for message in restored.messages], ["active"])
            self.assertEqual([message.content for message in restored.passive_context], ["passive"])


if __name__ == "__main__":
    unittest.main()
