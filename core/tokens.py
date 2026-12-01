"""Token estimates for fitting chat context into the model's window."""

# Per-message overhead for the role and chat-template markers.
_MESSAGE_OVERHEAD = 4


def estimate_tokens(text: str) -> int:
    """Estimate tokens without undercounting, whatever the language.

    ASCII text is counted at 3 characters per token (English prose is usually
    about 4, code about 3). Any other character counts one token per UTF-8
    byte, the most a byte-level tokenizer can need: Telugu script, for
    example, is 3 bytes per character and is often split into byte tokens by
    English-centric tokenizers. Overestimating only means keeping a little
    less history; underestimating would let Ollama silently cut the prompt.
    """
    ascii_chars = sum(1 for char in text if ord(char) < 128)
    other_bytes = len(text.encode("utf-8")) - ascii_chars
    return -(-ascii_chars // 3) + other_bytes


def message_tokens(message) -> int:
    return estimate_tokens(message["content"]) + _MESSAGE_OVERHEAD
