import unittest
from unittest import mock

import app as app_module


class TestModelsAPI(unittest.TestCase):
    def setUp(self): self.client = app_module.app.test_client()

    def test_models_returns_installed_registry_entries(self):
        with mock.patch.object(app_module, "list_models", return_value=[{"name":"phi3:mini","purpose":"general","options":{}}]):
            response = self.client.get("/models")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["models"][0]["name"], "phi3:mini")

    def test_chat_rejects_uninstalled_requested_model(self):
        with mock.patch.object(app_module, "resolve_model", return_value=None):
            response = self.client.post("/chat", json={"message":"Explain Python", "model":"missing:latest"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("not installed", response.get_json()["error"])

    def test_chat_forwards_selected_model_and_options(self):
        selected={"name":"phi3:mini","options":{"num_ctx":4096,"temperature":0.7}}
        with mock.patch.object(app_module, "resolve_model", return_value=selected), mock.patch.object(app_module, "ask_llm_stream", return_value=iter(["ok"])) as stream:
            response=self.client.post("/chat", json={"message":"Explain Python", "memory":False, "model":"phi3:mini"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(stream.call_args.kwargs["model"], "phi3:mini")
        self.assertEqual(stream.call_args.kwargs["options"], selected["options"])
