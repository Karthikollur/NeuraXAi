import unittest
from unittest import mock

from engines import model_registry


class TestModelRegistry(unittest.TestCase):
    def test_only_installed_models_are_returned(self):
        models = model_registry.available_models(["phi3:mini", "custom:latest"])
        self.assertEqual([model["name"] for model in models], ["custom:latest", "phi3:mini"])
        self.assertEqual(models[1]["purpose"], "general")
        self.assertEqual(models[0]["purpose"], "custom")

    def test_configured_options_are_applied(self):
        model = model_registry.find_model("phi3:mini", ["phi3:mini"])
        self.assertEqual(model["options"]["num_ctx"], 4096)
        self.assertEqual(model["options"]["temperature"], 0.7)

    def test_temperature_follows_the_configured_setting(self):
        with mock.patch.object(model_registry.config, "TEMPERATURE", 0.2):
            for name in ("phi3:mini", "qwen3.5:4b", "custom:latest"):
                with self.subTest(name=name):
                    model = model_registry.find_model(name, ["phi3:mini", "qwen3.5:4b", "custom:latest"])
                    self.assertEqual(model["options"]["temperature"], 0.2)

    def test_uninstalled_model_is_not_resolved(self):
        self.assertIsNone(model_registry.find_model("missing:latest", ["phi3:mini"]))
