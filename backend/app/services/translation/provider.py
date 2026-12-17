import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from app.core.config import get_settings


def _candidate_package_dirs() -> list[Path]:
    candidates = [
        Path.home() / ".local" / "share" / "argos-translate" / "packages",
        Path(os.environ.get("LOCALAPPDATA", ".")) / "argos-translate" / "packages",
        Path(os.environ.get("APPDATA", ".")) / "argos-translate" / "packages",
    ]
    seen = set()
    result = []
    for candidate in candidates:
        resolved = str(candidate)
        if resolved not in seen:
            seen.add(resolved)
            result.append(candidate)
    return result


def scan_installed_argos_pairs() -> list[dict[str, str]]:
    """Enumerate installed Argos pairs from package metadata without importing argostranslate."""
    pairs: list[dict[str, str]] = []
    for base in _candidate_package_dirs():
        if not base.is_dir():
            continue
        for package_dir in sorted(base.glob("translate-*")):
            metadata_file = package_dir / "metadata.json"
            if not metadata_file.is_file():
                continue
            try:
                metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            source = metadata.get("from_code")
            target = metadata.get("to_code")
            if source and target:
                pairs.append({"source": source, "target": target})
    return pairs


class TranslationProvider(ABC):
    """Replaceable translation backend. Ships local (Argos) and cloud (NVIDIA LLM) implementations."""

    name: str = "base"
    provider_type: str = "local"

    @abstractmethod
    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        raise NotImplementedError

    def is_available(self) -> bool:
        return True

    def supports(self, source_lang: str, target_lang: str) -> bool:
        return self.is_available()

    def installed_pairs(self) -> list[dict[str, str]]:
        return []

    def note(self) -> Optional[str]:
        return None


class ArgosTranslationProvider(TranslationProvider):
    """Offline local translation via Argos Translate (OPUS-MT on CTranslate2).

    Language pairs must be installed first (scripts/install_argos_models.py).
    Small download and memory footprint, but one pair per model and no
    Taglish code-switch handling.
    """

    name = "argos"
    provider_type = "local"

    def __init__(self) -> None:
        self._pairs = scan_installed_argos_pairs()
        self.is_warm = False

    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        from argostranslate import settings

        # Stanza (default sentencizer) has no Tagalog processors and MiniSBD's
        # model download fails SSL verification on this machine; the
        # language-independent spacy sentencizer (xx_sent_ud_sm) works for both.
        settings.chunk_type = settings.ChunkType.SPACY
        import argostranslate.translate

        translated = argostranslate.translate.translate(text, source_lang, target_lang)
        self.is_warm = True
        return translated

    def is_available(self) -> bool:
        return bool(self._pairs)

    def supports(self, source_lang: str, target_lang: str) -> bool:
        return {"source": source_lang, "target": target_lang} in self._pairs

    def installed_pairs(self) -> list[dict[str, str]]:
        return list(self._pairs)

    def note(self) -> Optional[str]:
        return "Local offline engine. No Taglish code-switch handling; one pair per installed model."

    def warmup(self) -> None:
        """Initialize the spacy sentencizer once (first call is slow, later calls are fast)."""
        if self._pairs:
            pair = self._pairs[0]
            self.translate("Hello. This is a warmup.", pair["source"], pair["target"])


class NvidiaLlmTranslationProvider(TranslationProvider):
    """Translation through the NVIDIA OpenAI-compatible API.

    Covers more language pairs and handles Taglish code-switching better,
    but requires internet access. Model configured via NVIDIA_CHAT_MODEL.
    """

    name = "nvidia"
    provider_type = "cloud"

    VERIFIED_PAIRS = [
        {"source": "en", "target": "tl"},
        {"source": "tl", "target": "en"},
        {"source": "en", "target": "fil"},
        {"source": "fil", "target": "en"},
    ]

    def __init__(self) -> None:
        self._settings = get_settings()

    def is_available(self) -> bool:
        return bool(self._settings.nvidia_api_key)

    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        from openai import OpenAI

        client = OpenAI(
            api_key=self._settings.nvidia_api_key,
            base_url=self._settings.nvidia_base_url,
            timeout=self._settings.llm_timeout_seconds,
        )
        prompt = (
            f"Translate the following text from {source_lang} to {target_lang}. "
            "Keep technical terms that have no natural translation. "
            "If the text mixes English and Filipino, treat it as Taglish. "
            "Output only the translation.\n\n"
            f"{text}"
        )
        completion = client.chat.completions.create(
            model=self._settings.nvidia_chat_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=512,
            temperature=0.1,
        )
        return (completion.choices[0].message.content or "").strip()

    def supports(self, source_lang: str, target_lang: str) -> bool:
        return self.is_available()

    def installed_pairs(self) -> list[dict[str, str]]:
        return list(self.VERIFIED_PAIRS)

    def note(self) -> Optional[str]:
        return "Cloud LLM translation. Verified for English/Filipino; other pairs are unverified. Requires internet."


def build_provider(name: Optional[str] = None) -> TranslationProvider:
    settings = get_settings()
    chosen = (name or settings.translation_provider).strip().lower()
    if chosen == "nvidia":
        return NvidiaLlmTranslationProvider()
    return ArgosTranslationProvider()


_all_providers: Optional[list[TranslationProvider]] = None


def get_translation_providers() -> list[TranslationProvider]:
    global _all_providers
    if _all_providers is None:
        _all_providers = [ArgosTranslationProvider(), NvidiaLlmTranslationProvider()]
    return _all_providers


def get_translation_provider() -> TranslationProvider:
    settings = get_settings()
    for provider in get_translation_providers():
        if provider.name == settings.translation_provider:
            return provider
    return build_provider()
