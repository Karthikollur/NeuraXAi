"""Deterministic commands for structured local facts."""

import json
import re

_CATEGORIES = "preferences|skills|hobbies|goals|projects"

# JSON schema for Ollama's structured output ("format"): an object holding a
# list, because a bare top-level array is the shape models most often break.
SUGGESTION_FORMAT = {
    "type": "object",
    "properties": {
        "facts": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "enum": _CATEGORIES.split("|")},
                    "value": {"type": "string"},
                },
                "required": ["category", "value"],
            },
        },
    },
    "required": ["facts"],
}
_FENCE = re.compile(r"^```[a-zA-Z]*\s*(.*?)\s*```$", re.DOTALL)


# Sentence punctuation that may trail a command or a value. Inner punctuation
# ("Node.js", "C++", "C#") is part of the value and is kept.
_TRAILING = ".,;:!? "


def _clean(value: str) -> str:
    """Collapse spaces and drop trailing sentence punctuation from a value."""
    return " ".join(value.split()).rstrip(_TRAILING)


def _values(raw: str) -> list[str]:
    """Split the documented multi-value syntax without guessing natural language."""
    parts = re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", raw)
    return [value for value in (_clean(part) for part in parts) if value]


def parse(text: str):
    # Commands match regardless of extra spaces or trailing punctuation, so
    # "Remove flask from my skills." is a command rather than a chat message
    # the model might answer with a removal that never happened.
    text = " ".join(text.split()).rstrip(_TRAILING)
    match = re.fullmatch(r"Remember that I know (.+)", text, re.IGNORECASE)
    if match:
        values = _values(match.group(1))
        return ("add", "skills", values) if values else None

    match = re.fullmatch(r"My goal is (.+)", text, re.IGNORECASE)
    if match:
        # A goal is a sentence ("to build and ship an app"), not a list.
        goal = _clean(match.group(1))
        return ("add", "goals", [goal]) if goal else None

    match = re.fullmatch(r"What (preferences|skills|hobbies|goals|projects) do I have", text, re.IGNORECASE)
    if match:
        return ("list", match.group(1).casefold(), None)

    match = re.fullmatch(r"Remove (.+) from my (preferences|skills|hobbies|goals|projects)", text, re.IGNORECASE)
    if match:
        value = _clean(match.group(1))
        return ("remove", match.group(2).casefold(), value) if value else None

    if text.casefold() == "show all my saved memories":
        return ("all", None, None)
    return None


def reply(command, memory) -> str:
    action, category, value = command
    if action == "add":
        added = [item for item in value if memory.add_fact(category, item)]
        duplicates = [item for item in value if item not in added]
        messages = []
        if added:
            messages.append(f"Saved {', '.join(added)} under {category}.")
        if duplicates:
            messages.append(f"{', '.join(duplicates)} is already saved under {category}.")
        return " ".join(messages)

    if action == "remove":
        if memory.remove_fact(category, value):
            return f"Removed {value} from {category}."
        return f"{value} is not saved under {category}."

    facts = memory.get_facts()
    if action == "list":
        return ", ".join(facts.get(category, [])) or f"No {category} saved."
    return "\n".join(
        f"{key}: {', '.join(values)}" for key, values in facts.items() if values
    ) or "No saved memories."


def _first_json_value(raw):
    """Return the first JSON value in model output, tolerating fences and prose."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group(1)
    decoder = json.JSONDecoder()
    for start, char in enumerate(text):
        if char in "[{":
            try:
                return decoder.raw_decode(text, start)[0]
            except json.JSONDecodeError:
                continue
    return None


def _candidate_list(raw):
    """Accept [...], {"facts": [...]} or a single {...} fact; anything else is empty."""
    data = _first_json_value(raw)
    if isinstance(data, dict):
        data = data["facts"] if "facts" in data else [data]
    return data if isinstance(data, list) else []


def suggested_facts(raw, existing):
    """Validate model JSON and discard duplicates before anything reaches storage."""
    candidates = _candidate_list(raw)

    suggestions = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        category, value = item.get("category"), item.get("value")
        if category not in _CATEGORIES.split("|") or not isinstance(value, str):
            continue
        value = " ".join(value.split())
        if not value or len(value) > 120:
            continue
        values = existing.get(category, [])
        if any(value.casefold() == known.rstrip(_TRAILING).casefold() for known in values):
            continue
        if not any(
            value.casefold() == proposed["value"].casefold()
            and category == proposed["category"]
            for proposed in suggestions
        ):
            suggestions.append({"category": category, "value": value})
    return suggestions
