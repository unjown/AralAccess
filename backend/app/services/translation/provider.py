from abc import ABC, abstractmethod

from app.core.config import get_settings


class TranslationProvider(ABC):
    """Replaceable translation backend. Phase 1 ships two implementations."""

    name: str = "base"

    @abstractmethod
    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        raise NotImplementedError

    def is_available(self) -> bool:
        return True


class ArgosTranslationProvider(TranslationProvider):
    """Offline local translation via Argos Translate (OPUS-MT on CTranslate2).

    Language pairs must be installed first (scripts/install_argos_models.py).
    Small download and memory footprint, but one pair per model and no
    Taglish code-switch handling.
    """

    name = "argos"

    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        from argostranslate import settings

        # Stanza (default sentencizer) has no Tagalog processors and MiniSBD's
        # model download fails SSL verification on this machine; the
        # language-independent spacy sentencizer (xx_sent_ud_sm) works for both.
        settings.chunk_type = settings.ChunkType.SPACY
        import argostranslate.translate

        return argostranslate.translate.translate(text, source_lang, target_lang)


class NvidiaLlmTranslationProvider(TranslationProvider):
    """Translation through the NVIDIA OpenAI-compatible API.

    Covers more language pairs and handles Taglish code-switching better,
    but requires internet access. Model configured via NVIDIA_CHAT_MODEL.
    """

    name = "nvidia"

    def __init__(self) -> None:
        self._settings = get_settings()

    def is_available(self) -> bool:
        return bool(self._settings.nvidia_api_key)

    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        from openai import OpenAI

        client = OpenAI(api_key=self._settings.nvidia_api_key, base_url=self._settings.nvidia_base_url)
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


def get_translation_provider() -> TranslationProvider:
    settings = get_settings()
    if settings.translation_provider == "nvidia":
        return NvidiaLlmTranslationProvider()
    return ArgosTranslationProvider()