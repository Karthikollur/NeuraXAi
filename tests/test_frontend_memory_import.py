"""Static regression checks for the browser's memory import dialog."""

from pathlib import Path
import re
import unittest


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class FrontendMemoryImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = SCRIPT_PATH.read_text(encoding="utf-8")
        start = source.index("function importMemory()")
        cls.flow = source[start:source.index("picker.click();", start)]

    def test_cancel_on_the_first_question_aborts_the_import(self):
        # Cancel used to mean "merge", so there was no way to back out after the preview.
        self.assertNotIn("Cancel to merge", self.flow)
        first_confirm = re.search(r"if \(!window\.confirm\([^;]*Import this backup\?[^;]*\)\) return;", self.flow)
        self.assertIsNotNone(first_confirm)
        self.assertLess(first_confirm.start(), self.flow.index('mode: merge ? "merge" : "replace"'))

    def test_replace_still_needs_its_own_confirmation(self):
        self.assertRegex(self.flow, r'if \(!merge && !window\.confirm\("Replace will delete[^"]*"\)\) return;')


if __name__ == "__main__":
    unittest.main()
