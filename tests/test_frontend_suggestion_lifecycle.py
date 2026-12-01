"""Static regression checks for browser-side suggestion lifecycle."""
import unittest
from pathlib import Path


APP_JS = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class TestFrontendSuggestionLifecycle(unittest.TestCase):
    def test_suggestions_do_not_block_chat_completion(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn("void showSuggestions(msg, fullText, aiDiv);", source)
        self.assertNotIn("await showSuggestions(msg, fullText, aiDiv);", source)

    def test_chips_disappear_when_memory_or_suggestions_are_switched_off(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn("if (!memoryToggle.checked) removeSuggestionChips();", source)
        self.assertIn("if (!suggestionsToggle.checked) removeSuggestionChips();", source)

    def test_approve_sends_the_memory_switch_and_reports_failures(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn("body: JSON.stringify({ ...suggestion, memory: memoryToggle.checked })", source)
        self.assertIn("chip.textContent = `Not saved: ", source)


if __name__ == "__main__":
    unittest.main()
