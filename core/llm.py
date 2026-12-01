"""Backward-compatible AI helpers backed by the configured model engine.

All provider HTTP logic lives in engines/. Existing routes and internal helpers
continue to import these small functions while Task 22 transitions callers.
"""

from engines import ollama_engine
from engines.base import EngineError
from engines.ollama_engine import OllamaEngine

# Keep the existing public error name and test seam stable during the migration.
OllamaError = EngineError
requests = ollama_engine.requests
_ENGINE = OllamaEngine()


def get_engine():
    """Return the engine that chat and internal AI helpers currently use."""
    return _ENGINE


def set_engine(engine):
    """Use ``engine`` for all model calls and return the previous one.

    This is the seam for tests (a fake engine instead of Ollama) and for a
    future model or engine selector.
    """
    global _ENGINE
    previous, _ENGINE = _ENGINE, engine
    return previous


def ask_llm_stream(messages):
    """Yield a streamed reply from the configured engine."""
    yield from _ENGINE.chat_stream(messages)


def ask_llm(messages, response_format=None):
    """Return one complete reply for summaries and structured internal work."""
    return _ENGINE.chat(messages, response_format=response_format)
