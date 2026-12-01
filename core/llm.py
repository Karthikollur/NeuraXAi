import json
import logging

import requests
from urllib3.exceptions import ReadTimeoutError

from core import config

_LOG = logging.getLogger(__name__)


def _options():
    return {"temperature": config.TEMPERATURE, "num_ctx": config.NUM_CTX}


def _check_prompt_size(data):
    """Log when Ollama's real prompt size exceeded the estimated budget."""
    used = data.get("prompt_eval_count")
    if isinstance(used, int) and used > config.CONTEXT_TOKENS:
        _LOG.warning(
            "Prompt used %d tokens, more than the %d-token context budget; the token "
            "estimate is too low for this model and Ollama may have cut the history.",
            used,
            config.CONTEXT_TOKENS,
        )


class OllamaError(Exception):
    """An Ollama failure with a message suitable for the chat UI."""


def ask_llm_stream(messages):
    model = config.MODEL
    base_url = config.OLLAMA_URL
    unreachable = f"Ollama is not reachable at {base_url}. Start Ollama and try again."
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        # Thinking models stream empty responses, hiding client disconnects and preventing Stop.
        "think": False,
        "options": _options(),
    }

    try:
        response = requests.post(
            f"{base_url.rstrip('/')}/api/chat",
            json=payload,
            stream=True,
            timeout=(config.CONNECT_TIMEOUT, config.READ_TIMEOUT),
        )
    except (requests.ConnectionError, requests.Timeout) as err:
        raise OllamaError(unreachable) from err

    try:
        status = response.status_code
        if status == 404:
            raise OllamaError(f'Model "{model}" is not installed. Run: ollama pull {model}')
        if not 200 <= status < 300:
            try:
                body = response.json()
            except (ValueError, requests.RequestException):
                body = None
            detail = body.get("error") if isinstance(body, dict) else None
            message = f"Ollama returned HTTP {status}"
            raise OllamaError(f"{message}: {detail}" if detail else f"{message}.")

        try:
            for line in response.iter_lines():
                if not line:
                    continue
                data = json.loads(line.decode("utf-8"))
                if not isinstance(data, dict):
                    raise OllamaError("Ollama sent an invalid streaming response.")
                if "error" in data:
                    raise OllamaError(str(data["error"]))
                if data.get("done"):
                    _check_prompt_size(data)
                    continue
                message = data.get("message")
                if not isinstance(message, dict) or not isinstance(message.get("content"), str):
                    raise OllamaError("Ollama sent an invalid streaming response.")
                yield message["content"]
        except (UnicodeDecodeError, json.JSONDecodeError) as err:
            raise OllamaError("Ollama sent an invalid streaming response.") from err
        except requests.Timeout as err:
            raise OllamaError("Ollama timed out while streaming a reply.") from err
        except requests.ConnectionError as err:
            if err.args and isinstance(err.args[0], ReadTimeoutError):
                raise OllamaError("Ollama timed out while streaming a reply.") from err
            raise OllamaError(unreachable) from err
    finally:
        response.close()


def ask_llm(messages, response_format=None):
    """Request one non-streaming Ollama reply for internal work such as summaries.

    ``response_format`` is passed to Ollama as ``format`` (a JSON schema) to
    constrain the reply to structured output.
    """
    model = config.MODEL
    base_url = config.OLLAMA_URL
    unreachable = f"Ollama is not reachable at {base_url}. Start Ollama and try again."
    try:
        response = requests.post(
            f"{base_url.rstrip('/')}/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False,
                "think": False,
                "options": _options(),
                **({"format": response_format} if response_format is not None else {}),
            },
            timeout=(config.CONNECT_TIMEOUT, config.READ_TIMEOUT),
        )
    except (requests.ConnectionError, requests.Timeout) as err:
        raise OllamaError(unreachable) from err

    try:
        if not 200 <= response.status_code < 300:
            raise OllamaError(f"Ollama returned HTTP {response.status_code}.")
        data = response.json()
        message = data.get("message") if isinstance(data, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise OllamaError("Ollama sent an invalid summary response.")
        return content
    except (ValueError, requests.RequestException) as err:
        raise OllamaError("Ollama sent an invalid summary response.") from err
    finally:
        response.close()
