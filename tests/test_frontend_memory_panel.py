"""Static regression checks for the browser's memory panel."""

from pathlib import Path
import unittest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class FrontendMemoryPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = SCRIPT_PATH.read_text(encoding="utf-8")
        start = source.index("async function refreshMemoryPanel()")
        cls.panel = source[start:source.index("\n}\n", start)]
        start = source.index('clearMemoryButton.addEventListener("click"')
        cls.wipe = source[start:source.index("\n});\n", start)]

    def test_failed_edit_or_delete_tells_the_user(self):
        self.assertIn("window.alert(`Not saved: ", self.panel)
        self.assertIn("window.alert(`Not deleted: ", self.panel)

    def test_wipe_confirmation_mentions_the_upgrade_backups(self):
        self.assertIn("including the old memory.json backups", self.wipe)
        self.assertIn("This cannot be undone.", self.wipe)


if __name__ == "__main__":
    unittest.main()
