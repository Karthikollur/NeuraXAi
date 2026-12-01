import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory


class TestChatSessions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(Path(temp.name) / "memory.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.llm = mock.patch.object(
            app_module, "ask_llm_stream", return_value=iter(["A reply."])
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.client = app_module.app.test_client()

    def create_session(self):
        response = self.client.post("/sessions")
        self.assertEqual(response.status_code, 201)
        return response.get_json()["id"]

    def chat(self, message, session_id):
        response = self.client.post(
            "/chat",
            json={"message": message, "memory": True, "session_id": session_id},
        )
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_new_session_has_empty_context_and_scoped_history(self):
        first_session = self.client.get("/sessions").get_json()["sessions"][0]["id"]
        self.chat("First topic", first_session)
        second_session = self.create_session()

        response = self.client.get(f"/sessions/{second_session}/messages")
        self.assertEqual(response.get_json(), {"messages": []})

        self.llm.return_value = iter(["Second reply."])
        self.chat("Second topic", second_session)
        prompt = self.llm.call_args.args[0]
        self.assertEqual(prompt[-1], {"role": "user", "content": "Second topic"})
        self.assertNotIn("First topic", [message["content"] for message in prompt])

    def test_first_user_message_sets_truncated_title(self):
        session_id = self.create_session()
        message = "A" * (memory.SESSION_TITLE_LIMIT + 10)
        self.chat(message, session_id)

        sessions = self.client.get("/sessions").get_json()["sessions"]
        session = next(item for item in sessions if item["id"] == session_id)
        self.assertEqual(session["title"], "A" * memory.SESSION_TITLE_LIMIT)

    def test_deleting_session_removes_messages_but_keeps_facts(self):
        session_id = self.create_session()
        self.chat("A removable message", session_id)
        memory.save_user_name("Alex")

        response = self.client.delete(f"/sessions/{session_id}")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(memory.get_user_name(), "Alex")
        # The rows themselves must be gone, not just hidden behind a 404.
        self.assertEqual(memory.get_session_messages(session_id), [])
        self.assertEqual(memory.search_messages("removable"), [])

        response = self.client.get(f"/sessions/{session_id}/messages")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json(), {"error": "session not found"})

    def test_default_session_cannot_be_deleted(self):
        self.chat("Keep this message", 1)

        response = self.client.delete("/sessions/1")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json(), {"error": "the default chat cannot be deleted"})
        self.assertEqual(
            [message["content"] for message in memory.get_session_messages(1)],
            ["Keep this message", "A reply."],
        )

        self.llm.return_value = iter(["Still works."])
        response = self.client.post("/chat", json={"message": "Explain Python", "memory": True})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_data(as_text=True), "Still works.")

    def test_chat_without_session_id_uses_default_session(self):
        response = self.client.post("/chat", json={"message": "Explain Python", "memory": True})
        self.assertEqual(response.status_code, 200)
        # The turn is saved once the streamed reply has been read.
        self.assertEqual(response.get_data(as_text=True), "A reply.")
        self.assertEqual(
            [message["content"] for message in memory.get_session_messages(1)],
            ["Explain Python", "A reply."],
        )

    def test_unknown_session_returns_json_404(self):
        for method, url, kwargs in (
            ("get", "/sessions/999/messages", {}),
            ("delete", "/sessions/999", {}),
            ("post", "/chat", {"json": {"message": "Hello", "session_id": 999}}),
        ):
            with self.subTest(url=url):
                response = getattr(self.client, method)(url, **kwargs)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.get_json(), {"error": "session not found"})


if __name__ == "__main__":
    unittest.main()
