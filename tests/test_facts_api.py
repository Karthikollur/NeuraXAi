import glob
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory


class TestFactsApi(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        self.data_dir = temporary_dir.name
        patcher = mock.patch.object(
            memory, "MEMORY_FILE", str(Path(temporary_dir.name) / "memory.json")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def test_list_edit_and_delete_individual_fact(self):
        memory.save_user_name("Alex")
        memory.add_fact("skills", "Python")

        response = self.client.get("/facts")
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            {"category": "skills", "value": "Python"},
            response.get_json()["facts"],
        )

        response = self.client.put(
            "/facts",
            json={"category": "skills", "previous_value": "Python", "value": "Flask"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(memory.get_facts()["skills"], ["Flask"])

        response = self.client.delete(
            "/facts", json={"category": "skills", "value": "Flask"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("skills", memory.get_facts())

    def test_editing_name_changes_name_lookup(self):
        memory.save_user_name("Alex")
        response = self.client.put(
            "/facts",
            json={"category": "user_name", "value": "Sam"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(memory.get_user_name(), "Sam")

    def test_delete_all_memory_resets_facts_messages_and_sessions(self):
        memory.save_user_name("Alex")
        memory.add_fact("skills", "Python")
        session = memory.create_session()["id"]
        memory.save_message("user", "Remember this", session)

        response = self.client.delete("/memory")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(memory.list_memory_facts(), [])
        self.assertEqual(memory.get_session_messages(1), [])
        self.assertEqual(memory.list_sessions(), [{"id": 1, "title": "Default"}])

    def readable_in(self, text):
        """Return the data files whose raw bytes still contain ``text``."""
        found = []
        for path in glob.glob(os.path.join(self.data_dir, "*")):
            with open(path, "rb") as handle:
                if text.encode() in handle.read():
                    found.append(os.path.basename(path))
        return found

    def test_delete_all_memory_leaves_nothing_readable_on_disk(self):
        # A v0.4.0 user who upgraded: the JSON memory was imported and kept as .bak.
        with open(memory.MEMORY_FILE, "w", encoding="utf-8") as legacy:
            json.dump({"facts": {"user_name": "Ravi"},
                       "history": [{"role": "user", "content": "PIN hint ZEBRA-4417"}]}, legacy)
        with open(memory.MEMORY_FILE + ".corrupt-20261130-101010", "w", encoding="utf-8") as broken:
            broken.write('{"history": "OLDSECRET-77"')
        memory.get_history()
        self.assertTrue(os.path.exists(memory.MEMORY_FILE + ".bak"))
        session = memory.create_session()["id"]
        memory.save_message("user", "my passport number is QX99812", session)
        memory.add_fact("projects", "SECRET-PROJECT-ORION")

        self.assertEqual(self.client.delete("/memory").status_code, 204)

        for secret in ("ZEBRA-4417", "Ravi", "OLDSECRET-77", "QX99812", "qx99812", "SECRET-PROJECT-ORION"):
            with self.subTest(secret=secret):
                self.assertEqual(self.readable_in(secret), [])
        self.assertEqual(
            sorted(os.listdir(self.data_dir)), [os.path.basename(memory.db_path())]
        )
        self.assertEqual(memory.list_sessions(), [{"id": 1, "title": "Default"}])

    def test_deleting_one_chat_or_fact_leaves_no_trace_on_disk(self):
        keep = memory.create_session()["id"]
        for number in range(300):
            memory.save_message("user", f"ordinary message {number} about python loops", keep)
        chat = memory.create_session()["id"]
        memory.save_message("user", "CHATSECRET-8830 is my locker code", chat)
        memory.add_fact("skills", "Python")
        memory.add_fact("skills", "FACTSECRET-5521")

        self.assertEqual(self.client.delete(f"/sessions/{chat}").status_code, 204)
        self.client.delete("/facts", json={"category": "skills", "value": "FACTSECRET-5521"})

        # "chatsecret" is how the search index stores the word.
        for secret in ("CHATSECRET-8830", "chatsecret", "FACTSECRET-5521"):
            with self.subTest(secret=secret):
                self.assertEqual(self.readable_in(secret), [])
        self.assertEqual(len(memory.search_messages("python")), 20)

    def test_edit_errors_explain_what_went_wrong(self):
        memory.add_fact("skills", "Python")
        memory.add_fact("skills", "Flask")
        cases = (
            ({"previous_value": "Flask", "value": "python"}, 409, "python is already saved under skills."),
            ({"previous_value": "Flask", "value": "   "}, 409, "The new value can't be empty."),
            ({"previous_value": "Django", "value": "Rust"}, 404, "memory entry not found"),
        )
        for body, status, error in cases:
            with self.subTest(body=body):
                response = self.client.put("/facts", json={"category": "skills", **body})
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.get_json(), {"error": error})
        self.assertEqual(memory.get_facts()["skills"], ["Python", "Flask"])


if __name__ == "__main__":
    unittest.main()
