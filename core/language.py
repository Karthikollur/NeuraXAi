"""Language detection for NeuraXAi (English, Telugu script, and Roman Telugu).

Returns ``"telugu"`` or ``"english"``:
1. Any Telugu-script character (U+0C00–U+0C7F) returns ``"telugu"``.
2. Otherwise, whole ASCII words (``[a-z]+``, case-insensitive) are checked
   against three tiers of Roman Telugu keywords:
   - Unambiguous (``UNAMBIGUOUS_ROMAN_TELUGU_WORDS``): words that are not
     normal words or names in English or other common languages, e.g.
     ``baagunnara``, ``cheyali``, ``enduku``, ``nenu``, ``raayali``.
   - Ambiguous (``AMBIGUOUS_ROMAN_TELUGU_WORDS``): Telugu words that are also
     names, places, abbreviations or words in other languages, e.g.
     ``peru`` (Peru), ``emi`` (EMI), ``unna`` (a German city), ``miru``
     (Japanese), ``enti`` (Italian).
   - Weak (``WEAK_ROMAN_TELUGU_WORDS``): very short or very common tokens that
     regularly appear together in English text, e.g. ``lo`` (lo-fi), ``ga``
     (Georgia, GA), ``em`` (em dash), ``idi`` (Idi Amin), ``mari`` (a name).

Threshold rule:
- At least 1 distinct unambiguous keyword -> ``"telugu"``.
- Otherwise, at least 2 distinct keywords (ambiguous or weak), of which at
  least 1 is ambiguous (not weak) -> ``"telugu"``. Weak words only support an
  ambiguous one; they never decide on their own.
- A single ambiguous word (``"Tell me about Peru"``, ``"Unna, Germany"``) or
  any number of weak words (``"lo-fi playlists in Atlanta, GA"``) returns
  ``"english"``.
- Empty, whitespace, numeric, or unknown input returns ``"english"``.
"""
import re

TELUGU_REGEX = re.compile(r"[\u0C00-\u0C7F]")
WORD_REGEX = re.compile(r"\b[a-z]+\b")

UNAMBIGUOUS_ROMAN_TELUGU_WORDS = frozenset({
    "avunu",
    "baagundi",
    "baagunnanu",
    "baagunnara",
    "bagundi",
    "bagunnanu",
    "bagunnara",
    "chaala",
    "cheppandi",
    "cheppu",
    "chesthunnaru",
    "chesthunnav",
    "chestundi",
    "chestunnaru",
    "chestunnav",
    "cheyali",
    "cheyyali",
    "cheyyi",
    "chudu",
    "chupinchu",
    "ekkada",
    "elaaga",
    "emiti",
    "enduku",
    "eppudu",
    "evaru",
    "kaadu",
    "kaavali",
    "kavali",
    "ledu",
    "manamu",
    "meeru",
    "naaku",
    "naku",
    "namaskaram",
    "nenu",
    "raayali",
    "rayali",
    "telugulo",
    "unnaru",
    "unnav",
    "unnavu",
    "vaddu",
})

AMBIGUOUS_ROMAN_TELUGU_WORDS = frozenset({
    "adi",
    "ante",
    "chala",
    "emi",
    "enti",
    "manam",
    "mee",
    "miru",
    "naa",
    "oka",
    "peru",
    "undi",
    "unna",
})

WEAK_ROMAN_TELUGU_WORDS = frozenset({
    "ani",
    "ela",
    "em",
    "ga",
    "idi",
    "lo",
    "mari",
})

def detect_language(text: str) -> str:
    """Detect whether *text* is English or Telugu (script or Roman Telugu)."""
    if not text or not isinstance(text, str):
        return "english"

    if TELUGU_REGEX.search(text):
        return "telugu"

    words = set(WORD_REGEX.findall(text.lower()))
    if not words:
        return "english"

    if words & UNAMBIGUOUS_ROMAN_TELUGU_WORDS:
        return "telugu"

    ambiguous = words & AMBIGUOUS_ROMAN_TELUGU_WORDS
    weak = words & WEAK_ROMAN_TELUGU_WORDS
    if ambiguous and len(ambiguous) + len(weak) >= 2:
        return "telugu"

    return "english"
