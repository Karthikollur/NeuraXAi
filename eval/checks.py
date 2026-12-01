"""Deterministic checks used by the local evaluation runner."""
import re

TELUGU = re.compile(r"[ఀ-౿]")
# "- item", "* item", "• item", "1. item" and "1) item" all count as list items.
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
KINDS = {
    "contains", "contains_any", "not_contains", "max_lines", "min_lines",
    "min_bullets", "max_bullets", "telugu", "no_telugu",
}


def evaluate(response, checks):
    lines = [line for line in response.splitlines() if line.strip()]
    bullets = sum(bool(BULLET.match(line)) for line in lines)
    folded = response.casefold()
    results = []
    for check in checks:
        kind, value = check["kind"], check["value"]
        if kind == "contains":
            ok = str(value).casefold() in folded
        elif kind == "contains_any":
            ok = any(str(option).casefold() in folded for option in value)
        elif kind == "not_contains":
            ok = str(value).casefold() not in folded
        elif kind == "max_lines":
            ok = len(lines) <= value
        elif kind == "min_lines":
            ok = len(lines) >= value
        elif kind == "min_bullets":
            ok = bullets >= value
        elif kind == "max_bullets":
            ok = bullets <= value
        elif kind == "telugu":
            ok = bool(TELUGU.search(response))
        elif kind == "no_telugu":
            ok = not TELUGU.search(response)
        else:
            raise ValueError(f"Unknown check kind: {kind}")
        results.append({"kind": kind, "value": value, "passed": ok})
    return results
