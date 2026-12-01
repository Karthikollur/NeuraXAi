import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory
from core.facts import SUGGESTION_FORMAT, suggested_facts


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

        approved = self.client.post(
            "/suggestions/approve", json={"category": "skills", "value": "Docker", "memory": True}
        )
        self.assertEqual(approved.status_code, 201)
        self.assertEqual(memory.get_facts(), {"skills": ["Docker"]})

    def test_malformed_or_duplicate_output_is_ignored(self):
        memory.add_fact("skills", "Python")
        malformed, _ = self.suggestions({"message": "I have been learning Python lately", "reply": "Nice!", "memory": True}, "not json")
        duplicate, _ = self.suggestions(
            {"message": "I have been learning Python lately", "reply": "Nice!", "memory": True},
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

    def test_common_model_output_shapes_are_understood(self):
        item = '{"category": "skills", "value": "Docker"}'
        docker = [{"category": "skills", "value": "Docker"}]
        cases = [
            ("bare array", f"[{item}]", docker),
            ("schema object", '{"facts": [' + item + "]}", docker),
            ("json fence", f"```json\n[{item}]\n```", docker),
            ("fenced schema object", '```\n{"facts": [' + item + "]}\n```", docker),
            ("prose before the array", f"Here are the facts:\n[{item}]", docker),
            ("single object", item, docker),
            ("empty facts", '{"facts": []}', []),
            ("facts is not a list", '{"facts": "Docker"}', []),
            ("unclosed array", '[{"category": "skills", "value": "Docker"', []),
            ("no JSON at all", "I could not find any facts.", []),
        ]
        for label, raw, expected in cases:
            with self.subTest(label=label):
                self.assertEqual(suggested_facts(raw, {}), expected)

    def test_model_is_asked_for_structured_output(self):
        response, llm = self.suggestions(
            {"message": "I've been learning Docker.", "reply": "Great!", "memory": True},
            '{"facts": [{"category": "skills", "value": "Docker"}]}',
        )
        self.assertEqual(response.get_json(), {"suggestions": [{"category": "skills", "value": "Docker"}]})
        self.assertEqual(llm.call_args.kwargs["response_format"], SUGGESTION_FORMAT)

    def test_turns_without_new_facts_skip_the_model(self):
        for message in (
            "hi",                              # shortcut reply
            "thanks a lot",                    # shortcut reply
            "My name is Alex",                 # name capture
            "Remember that I know Python",     # memory command, already saved
            "Docker basics",                   # under three words
        ):
            with self.subTest(message=message):
                response, llm = self.suggestions(
                    {"message": message, "reply": "OK.", "memory": True},
                    '{"facts": [{"category": "skills", "value": "Docker"}]}',
                )
                self.assertEqual(response.get_json(), {"suggestions": []})
                llm.assert_not_called()

    def test_approve_refuses_while_memory_is_off(self):
        for body in (
            {"category": "skills", "value": "Docker", "memory": False},
            {"category": "skills", "value": "Docker"},
        ):
            with self.subTest(body=body):
                response = self.client.post("/suggestions/approve", json=body)
                self.assertEqual(response.status_code, 409)
                self.assertEqual(response.get_json(), {"error": "Memory is off, so nothing was saved"})
        self.assertEqual(memory.get_facts(), {})


if __name__ == "__main__":
    unittest.main()
