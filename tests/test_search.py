import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import memory


class TestConversationSearch(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        patcher = mock.patch.object(
            memory, "MEMORY_FILE", str(Path(temporary_dir.name) / "memory.json")
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def test_search_returns_old_session_title_and_highlighted_snippet(self):
        session_id = memory.create_session()["id"]
        memory.save_message("user", "Discuss Flask blueprints today", session_id)

        response = self.client.get("/search?q=Flask")
        self.assertEqual(response.status_code, 200)
        result = response.get_json()["results"][0]
        self.assertEqual(result["session_id"], session_id)
        self.assertEqual(result["title"], "Discuss Flask blueprints today")
        self.assertIn("<mark>Flask</mark>", result["snippet"])
        self.assertIn("created_at", result)

    def test_deleted_session_messages_and_invalid_syntax_return_no_results(self):
        session_id = memory.create_session()["id"]
        memory.save_message("user", "A removable search phrase", session_id)
        self.assertTrue(memory.delete_session(session_id))

        self.assertEqual(self.client.get("/search?q=removable").get_json(), {"results": []})
        self.assertEqual(self.client.get('/search?q="unterminated').get_json(), {"results": []})

    def search(self, query):
        response = self.client.get("/search", query_string={"q": query})
        self.assertEqual(response.status_code, 200)
        return response.get_json()["results"]

    def test_punctuation_is_searched_as_plain_text(self):
        session_id = memory.create_session()["id"]
        for text in (
            "How do I install node.js on Windows?",
            "What's the difference between C++ and C#?",
            "My e-mail setup with Python 3.10 keeps failing",
        ):
            memory.save_message("user", text, session_id)

        for query, expected in (
            ("node.js", "node.js"),
            ("What's", "difference"),
            ("C++", "C++"),
            ("C#", "C#"),
            ("e-mail", "setup"),
            ("3.10", "failing"),
            ("Python 3.10", "failing"),
        ):
            with self.subTest(query=query):
                results = self.search(query)
                self.assertEqual(len(results), 1, results)
                self.assertIn(expected, results[0]["snippet"].replace("<mark>", "").replace("</mark>", ""))

    def test_partial_words_match_while_typing(self):
        session_id = memory.create_session()["id"]
        memory.save_message("user", "Explain Python decorators please", session_id)
        for query in ("pyth", "Python", "decorator", "decorat", "explain dec"):
            with self.subTest(query=query):
                self.assertEqual(len(self.search(query)), 1)
        self.assertEqual(self.search("decorators extra"), [])  # every word must match

    def test_fts_keywords_and_quotes_are_plain_text(self):
        session_id = memory.create_session()["id"]
        memory.save_message("user", "Do NOT use eval and exec together", session_id)
        self.assertEqual(len(self.search("NOT")), 1)
        self.assertEqual(len(self.search("eval AND exec")), 1)
        self.assertEqual(len(self.search('"eval"')), 1)
        for query in ('"', "+++", "   ", "(", "*"):
            with self.subTest(query=query):
                self.assertEqual(self.search(query), [])


if __name__ == "__main__":
    unittest.main()
