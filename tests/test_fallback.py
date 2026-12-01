import unittest
from unittest import mock

import app as app_module
from core import config
from core.llm import OllamaError
from engines.model_router import first_token_with_fallback


class TestModelFallback(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    def test_health_reports_reachable_default_model(self):
        with mock.patch.object(app_module, "list_models", return_value=[{"name": "phi3:mini"}]):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"reachable": True, "model": "phi3:mini", "installed": True})

    def test_health_reports_missing_default_model(self):
        with mock.patch.object(app_module, "list_models", return_value=[]):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["installed"], False)

    def test_fallback_retries_before_first_token_and_names_model(self):
        def primary():
            raise OllamaError("Model unavailable")
            yield ""

        first, stream, used = first_token_with_fallback(primary(), lambda: iter(["fallback answer"]), "phi3:mini")
        self.assertEqual((first, list(stream), used), ("fallback answer", [], "phi3:mini"))

    def test_fallback_never_replaces_started_response(self):
        def primary():
            yield "primary answer"
            raise OllamaError("late failure")

        first, stream, used = first_token_with_fallback(primary(), lambda: iter(["fallback"]), "phi3:mini")
        self.assertEqual((first, used), ("primary answer", None))
        with self.assertRaisesRegex(OllamaError, "late failure"):
            list(stream)

    def test_chat_uses_fallback_before_first_token(self):
        def fail():
            raise OllamaError("primary unavailable")
            yield ""

        with mock.patch.object(config, "FALLBACK_MODEL", "phi3:mini"), \
                mock.patch.object(config, "MODEL", "missing:latest"), \
                mock.patch.object(app_module, "resolve_model", return_value={"options": {}}), \
                mock.patch.object(app_module, "ask_llm_stream", side_effect=[fail(), iter(["ok"])]):
            response = self.client.post("/chat", json={"message": "Explain Python", "memory": False})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-NeuraXAi-Fallback-Model"], "phi3:mini")
        self.assertEqual(response.get_data(as_text=True), "ok")


if __name__ == "__main__":
    unittest.main()
