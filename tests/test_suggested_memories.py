import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory


class TestSuggestedMemories(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(Path(temp.name) / "memory.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def suggestions(self, payload, response="[]"):
        with mock.patch.object(app_module, "ask_llm", return_value=response) as llm:
            result = self.client.post("/suggestions", json=payload)
        return result, llm

    def test_proposal_does_not_write_until_explicit_approval(self):
        response, _ = self.suggestions(
            {"message": "I've been learning Docker.", "reply": "Great!", "memory": True},
            '[{"category":"skills","value":"Docker"}]',
        )
        self.assertEqual(response.get_json(), {"suggestions": [{"category": "skills", "value": "Docker"}]})
        self.assertEqual(memory.get_facts(), {})

        approved = self.client.post("/suggestions/approve", json={"category": "skills", "value": "Docker"})
        self.assertEqual(approved.status_code, 201)
        self.assertEqual(memory.get_facts(), {"skills": ["Docker"]})

    def test_malformed_or_duplicate_output_is_ignored(self):
        memory.add_fact("skills", "Python")
        malformed, _ = self.suggestions({"message": "hello", "reply": "hi", "memory": True}, "not json")
        duplicate, _ = self.suggestions(
            {"message": "hello", "reply": "hi", "memory": True},
            '[{"category":"skills","value":"python"}]',
        )
        self.assertEqual(malformed.get_json(), {"suggestions": []})
        self.assertEqual(duplicate.get_json(), {"suggestions": []})
        self.assertEqual(memory.get_facts(), {"skills": ["Python"]})

    def test_memory_off_skips_model_and_storage(self):
        response, llm = self.suggestions(
            {"message": "I like chess", "reply": "Nice!", "memory": False},
            '[{"category":"hobbies","value":"chess"}]',
        )
        self.assertEqual(response.get_json(), {"suggestions": []})
        llm.assert_not_called()
        self.assertEqual(memory.get_facts(), {})


if __name__ == "__main__":
    unittest.main()
