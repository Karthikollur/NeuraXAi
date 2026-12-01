"""Regression checks for browser-side chat search rendering."""
import unittest
from pathlib import Path


APP_JS = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class TestFrontendSearchContract(unittest.TestCase):
    def test_highlight_marker_pattern_is_parseable(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn(r"snippet.split(/(<\/?mark>)/)", source)
        self.assertNotIn(r"snippet.split(/(<\\/?mark>)/)", source)

    def test_search_waits_for_typing_and_ignores_stale_replies(self):
        source = APP_JS.read_text(encoding="utf-8")
        self.assertIn("searchTimer = setTimeout(searchSessions, 200);", source)
        self.assertNotIn('searchInput.addEventListener("input", () => searchSessions());', source)
        self.assertEqual(source.count("if (searchId !== latestSearch) return;"), 2)


if __name__ == "__main__":
    unittest.main()
