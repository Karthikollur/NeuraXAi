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
        self.assertIn('...(modelSelect.value ? { model: modelSelect.value } : {})', source)
