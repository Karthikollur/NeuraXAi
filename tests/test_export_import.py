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


if __name__ == "__main__":
    unittest.main()
