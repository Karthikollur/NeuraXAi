"""Static regression checks for browser-side suggestion lifecycle."""
import unittest
from pathlib import Path


APP_JS = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class TestFrontendSuggestionLifecycle(unittest.TestCase):
    def test_suggestions_do_not_block_chat_completion(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn("void showSuggestions(msg, fullText, aiDiv);", source)
        self.assertNotIn("await showSuggestions(msg, fullText, aiDiv);", source)


if __name__ == "__main__":
    unittest.main()
