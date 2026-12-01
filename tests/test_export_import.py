import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory


class TestMemoryExportImport(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        patcher = mock.patch.object(
            memory, "MEMORY_FILE", str(Path(temporary_dir.name) / "memory.json")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def export(self):
        response = self.client.get("/memory/export")
        self.assertEqual(response.status_code, 200)
        return json.loads(response.get_data(as_text=True))

    def test_export_wipe_replace_import_round_trip(self):
        memory.save_user_name("Alex")
        memory.add_fact("skills", "Python")
        session = memory.create_session()["id"]
        memory.save_message("user", "Backup this chat", session)
        memory.save_message("assistant", "Saved", session)
        original = self.export()

        self.assertEqual(self.client.delete("/memory").status_code, 204)
        preview = self.client.post(
            "/memory/import", json={"backup": original, "mode": "preview"}
        )
        self.assertEqual(preview.get_json(), {"facts": 2, "sessions": 2, "messages": 2})

        restored = self.client.post(
            "/memory/import", json={"backup": original, "mode": "replace"}
        )
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(self.export(), original)

    def test_bad_backup_changes_nothing(self):
        memory.save_user_name("Alex")
        original = self.export()
        response = self.client.post(
            "/memory/import",
            json={"backup": {"version": 99, "facts": {}, "sessions": []}, "mode": "replace"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Unsupported", response.get_json()["error"])
        self.assertEqual(self.export(), original)

    def test_realistic_backup_round_trips(self):
        # Around 250 KB: far above the chat-message body cap, which used to
        # reject any backup over ~48 KB (about 35 chat turns) with a 413.
        for turn in range(200):
            memory.save_message("user", f"Question {turn}: " + "how do Python loops work? " * 15)
            memory.save_message("assistant", f"Answer {turn}: " + "here is a detailed explanation. " * 20)
        original = self.export()
        body_size = len(json.dumps({"backup": original, "mode": "replace"}).encode())
        self.assertGreater(body_size, app_module.app.config["MAX_CONTENT_LENGTH"])

        preview = self.client.post("/memory/import", json={"backup": original, "mode": "preview"})
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.get_json()["messages"], 400)

        self.assertEqual(self.client.delete("/memory").status_code, 204)
        restored = self.client.post("/memory/import", json={"backup": original, "mode": "replace"})
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(self.export(), original)

    def test_import_has_its_own_size_cap(self):
        with mock.patch.object(app_module.config, "MAX_IMPORT_BYTES", 1000):
            response = self.client.post(
                "/memory/import", data=b"x" * 1001, content_type="application/json"
            )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.get_json(), {"error": "Request body is too large"})

        # The larger import cap must not loosen the cap on other routes.
        chat_limit = app_module.app.config["MAX_CONTENT_LENGTH"]
        response = self.client.post(
            "/chat", data=b"x" * (chat_limit + 1), content_type="application/json"
        )
        self.assertEqual(response.status_code, 413)

    def test_replace_without_default_chat_keeps_default_chat(self):
        backup = {
            "version": 1,
            "facts": {},
            "sessions": [{
                "id": 2,
                "title": "Python chat",
                "created_at": "2026-12-01 10:00:00",
                "messages": [],
            }],
        }
        response = self.client.post("/memory/import", json={"backup": backup, "mode": "replace"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            sorted(session["id"] for session in memory.list_sessions()), [1, 2]
        )

        with mock.patch.object(app_module, "ask_llm_stream", return_value=iter(["A reply."])):
            response = self.client.post("/chat", json={"message": "Explain Python", "memory": True})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_data(as_text=True), "A reply.")

    def test_rejects_message_roles_other_than_user_and_assistant(self):
        memory.save_user_name("Alex")
        original = self.export()
        for role in ("system", "tool", ""):
            backup = {
                "version": 1,
                "facts": {},
                "sessions": [{
                    "id": 1,
                    "title": "Default",
                    "created_at": "2026-12-01 10:00:00",
                    "messages": [{"role": role, "content": "Hi", "created_at": "2026-12-01 10:00:00"}],
                }],
            }
            with self.subTest(role=role):
                response = self.client.post("/memory/import", json={"backup": backup, "mode": "replace"})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.export(), original)

    def test_replace_import_leaves_no_trace_of_replaced_messages(self):
        session = memory.create_session()["id"]
        memory.save_message("user", "IMPORTSECRET-1234 old note", session)
        backup = {"version": 1, "facts": {}, "sessions": [{
            "id": 1, "title": "Default", "created_at": "2026-12-01 10:00:00",
            "messages": [{"role": "user", "content": "fresh start", "created_at": "2026-12-01 10:00:00"}],
        }]}
        response = self.client.post("/memory/import", json={"backup": backup, "mode": "replace"})
        self.assertEqual(response.status_code, 200)
        with open(memory.db_path(), "rb") as database:
            raw = database.read()
        self.assertNotIn(b"IMPORTSECRET-1234", raw)
        self.assertNotIn(b"importsecret", raw)


if __name__ == "__main__":
    unittest.main()
