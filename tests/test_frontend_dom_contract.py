import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP_JS = ROOT / "web" / "static" / "app.js"
INDEX_HTML = ROOT / "web" / "templates" / "index.html"


class TestFrontendDomContract(unittest.TestCase):
    def setUp(self):
        self.script = APP_JS.read_text(encoding="utf-8")
        self.template = INDEX_HTML.read_text(encoding="utf-8")

    def test_javascript_element_ids_exist_in_template(self):
        required_ids = set(re.findall(r'document\\.getElementById\\("([^"]+)"\\)', self.script))
        template_ids = set(re.findall(r'\\bid="([^"]+)"', self.template))

        self.assertTrue(required_ids)
        self.assertSetEqual(required_ids - template_ids, set())

    def test_page_loads_the_chat_script(self):
        self.assertIn('<script src="/static/app.js"></script>', self.template)
