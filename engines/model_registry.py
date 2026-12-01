"""Configured model metadata merged with the models installed in Ollama."""

from core import config

# Unknown installed models remain usable with the default options below.
# Temperature comes from NEURAXAI_TEMPERATURE for every model; add a
# "temperature" entry here only to override it for one model on purpose.
_CONFIGURED = {
    "phi3:mini": {"purpose": "general", "context_tokens": 4096, "size_gb": 2.2},
    "qwen3.5:4b": {"purpose": "general", "context_tokens": 8192, "size_gb": 2.6},
}


def available_models(installed):
    """Return metadata only for model tags currently installed in Ollama."""
    models = []
    for name in sorted(set(installed)):
        configured = _CONFIGURED.get(name, {})
        context = configured.get("context_tokens", config.NUM_CTX)
        temperature = configured.get("temperature", config.TEMPERATURE)
        models.append({
            "name": name,
            "purpose": configured.get("purpose", "custom"),
            "context_tokens": context,
            "size_gb": configured.get("size_gb"),
            "options": {"num_ctx": context, "temperature": temperature},
        })
    return models


def find_model(name, installed):
    """Return the installed model record for *name*, or None when unavailable."""
    return next((model for model in available_models(installed) if model["name"] == name), None)
