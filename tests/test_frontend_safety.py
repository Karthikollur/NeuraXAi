import unittest
from pathlib import Path


APP_JS = Path(__file__).resolve().parents[1] / "web" / "static" / "app.js"


class TestFrontendRendererSafety(unittest.TestCase):
    def setUp(self):
        self.source = APP_JS.read_text(encoding="utf-8")

    def test_renderer_uses_dom_nodes_and_text_content(self):
        self.assertIn("function renderReply(container, text)", self.source)
        self.assertIn("document.createElement", self.source)
        self.assertIn(".textContent", self.source)

    def test_model_rendering_does_not_use_html_parsing_sinks(self):
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
            with self.subTest(sink=sink):
                self.assertNotIn(sink, self.source)

    def test_interactive_controls_do_not_use_inline_handlers(self):
        self.assertNotIn(".onclick", self.source)
        self.assertIn("addEventListener", self.source)
