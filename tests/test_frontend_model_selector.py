import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestFrontendModelSelector(unittest.TestCase):
    def test_template_has_disabled_model_select(self):
        source=(ROOT/"web/templates/index.html").read_text(encoding="utf-8")
        self.assertIn('id="model-select"', source)
        self.assertIn("disabled", source)

    def test_selector_fetches_models_and_persists_choice(self):
        source=(ROOT/"web/static/app.js").read_text(encoding="utf-8")
        self.assertIn('requestJSON("/models")', source)
        self.assertIn('localStorage.setItem(modelKey, modelSelect.value)', source)
        self.assertIn('...(!modelSelect.disabled && modelSelect.value ? { model: modelSelect.value } : {})', source)

    def test_models_load_when_the_page_opens(self):
        # initializeModels() was only called inside the "Delete all memory"
        # handler, so chat sent model "Loading models…" until memory was wiped.
        source=(ROOT/"web/static/app.js").read_text(encoding="utf-8")
        self.assertRegex(source, r"\ninitializeSessions\(\);\ninitializeModels\(\);\n")
        start=source.index('clearMemoryButton.addEventListener("click"')
        self.assertNotIn("initializeModels()", source[start:source.index("\n});\n", start)])

    def test_placeholder_option_has_no_model_name(self):
        source=(ROOT/"web/templates/index.html").read_text(encoding="utf-8")
        self.assertIn('<option value="">Loading models…</option>', source)
