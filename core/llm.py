"""Backward-compatible AI helpers backed by the configured model engine."""

from engines import ollama_engine
from engines.base import EngineError
from engines.model_registry import available_models as registry_models, find_model
from engines.ollama_engine import OllamaEngine

OllamaError = EngineError
requests = ollama_engine.requests
_ENGINE = OllamaEngine()


def ask_llm_stream(messages, *, model=None, options=None):
    """Yield a streamed reply, optionally using one installed model and its options."""
    engine = _ENGINE if model is None else OllamaEngine(model=model)
    yield from engine.chat_stream(messages, options=options)


def ask_llm(messages, response_format=None):
    """Return one complete reply for summaries and structured internal work."""
    return _ENGINE.chat(messages, response_format=response_format)


def list_models():
    """Return registry metadata for tags currently installed in Ollama."""
    return registry_models(_ENGINE.list_models())


def resolve_model(name):
    """Validate a requested model against the currently installed Ollama tags."""
    return find_model(name, _ENGINE.list_models())
