import re
from functools import lru_cache
from typing import Optional

_TOKEN_RE = re.compile(r"[a-z]+")

_FILIPINO_MARKERS = {
    "ang", "mga", "ng", "sa", "ako", "ikaw", "siya", "tayo", "kayo", "sila",
    "hindi", "oo", "opo", "ooopo", "meron", "walang", "wala", "hoy", "po",
    "ang", "ba", "kasi", "dapat", "ginagamit", "gamit", "gusto", "ayon",
    "puwersa", "galaw", "liwanag", "init", "tanong", "sagot", "aralin",
    "ito", "iyon", "doon", "dito", "bawat", "lahat", "ilang",
}

_ENGLISH_MARKERS = {
    "the", "is", "are", "was", "were", "be", "been", "what", "how", "why",
    "when", "where", "this", "that", "these", "those", "with", "from",
    "resistance", "voltage", "current", "circuit", "force", "motion",
    "acceleration", "velocity", "energy", "power", "function", "graph",
    "slope", "angle", "mass", "newton", "ohm", "sort", "sorting",
}


@lru_cache(maxsize=1)
def get_whisper_language_codes() -> tuple[str, ...]:
    from faster_whisper.tokenizer import _LANGUAGE_CODES

    return tuple(sorted(_LANGUAGE_CODES))


def detect_language(text: str) -> Optional[str]:
    """Deterministic heuristic used only when Whisper auto-detection is inconclusive."""
    tokens = [t for t in _TOKEN_RE.findall(text.lower()) if t]
    if not tokens:
        return None
    filipino = sum(1 for t in tokens if t in _FILIPINO_MARKERS)
    english = sum(1 for t in tokens if t in _ENGLISH_MARKERS)
    if filipino > english * 1.5 and filipino >= 2:
        return "tl"
    if english > filipino * 1.5 and english >= 2:
        return "en"
    return None