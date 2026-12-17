from typing import Optional

LANGUAGE_ALIASES = {
    "en": "en",
    "eng": "en",
    "english": "en",
    "tl": "tl",
    "fil": "tl",
    "filipino": "tl",
    "tagalog": "tl",
    "taglish": "taglish",
}

OUTPUT_LANGUAGES = ("en", "tl", "taglish")


def normalize_language_code(code: str) -> Optional[str]:
    if not code:
        return None
    return LANGUAGE_ALIASES.get(code.strip().lower())