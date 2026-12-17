import asyncio
import time
from dataclasses import dataclass
from typing import Optional

from app.core.config import get_settings
from app.core.languages import normalize_language_code
from app.services.translation.cache import TranslationCache
from app.services.translation.provider import TranslationProvider, get_translation_provider
from app.services.translation.science_glossary import refine_scientific_translation


@dataclass
class TranslationOutcome:
    status: str
    text: Optional[str] = None
    provider: Optional[str] = None
    provider_type: Optional[str] = None
    latency_ms: int = 0
    code: Optional[str] = None
    message: Optional[str] = None
    cache_hit: bool = False


class TranslationManager:
    """Async wrapper around a TranslationProvider with cache, pair checks and timeout."""

    def __init__(self) -> None:
        settings = get_settings()
        self._cache = TranslationCache(settings.translation_cache_size)
        self._timeout = settings.translation_timeout_seconds
        self._cold_timeout = settings.translation_cold_timeout_seconds
        self._max_concurrency = settings.translation_max_concurrency
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._semaphore_loop: Optional[asyncio.AbstractEventLoop] = None
        self._provider: Optional[TranslationProvider] = None

    @property
    def provider(self) -> TranslationProvider:
        if self._provider is None:
            self._provider = get_translation_provider()
        return self._provider

    def _get_semaphore(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        if self._semaphore is None or self._semaphore_loop is not loop:
            self._semaphore = asyncio.Semaphore(self._max_concurrency)
            self._semaphore_loop = loop
        return self._semaphore

    def cached(self, text: str, source: str, target: str) -> Optional[str]:
        return self._cache.get(self.provider.name, source, target, text)

    async def translate(self, text: str, source: str, target: str) -> TranslationOutcome:
        source_code = normalize_language_code(source) or source
        target_code = normalize_language_code(target) or target
        provider = self.provider

        if not text or not text.strip():
            return TranslationOutcome(status="skipped", provider=provider.name, provider_type=provider.provider_type)
        if source_code == target_code:
            return TranslationOutcome(status="skipped", provider=provider.name, provider_type=provider.provider_type)
        if not provider.is_available():
            return TranslationOutcome(
                status="unavailable",
                provider=provider.name,
                provider_type=provider.provider_type,
                code="translation_unavailable",
                message=f"Provider '{provider.name}' is not available.",
            )
        if not provider.supports(source_code, target_code):
            return TranslationOutcome(
                status="unavailable",
                provider=provider.name,
                provider_type=provider.provider_type,
                code="translation_unavailable",
                message=f"Provider '{provider.name}' does not support {source_code} -> {target_code}.",
            )

        cached = self._cache.get(provider.name, source_code, target_code, text)
        if cached is not None:
            return TranslationOutcome(
                status="complete",
                text=cached,
                provider=provider.name,
                provider_type=provider.provider_type,
                cache_hit=True,
            )

        started = time.monotonic()
        timeout = self._timeout if getattr(provider, "is_warm", True) else self._cold_timeout
        try:
            async with self._get_semaphore():
                translated = await asyncio.wait_for(
                    asyncio.to_thread(provider.translate, text, source_code, target_code),
                    timeout=timeout,
                )
        except asyncio.TimeoutError:
            return TranslationOutcome(
                status="failed",
                provider=provider.name,
                provider_type=provider.provider_type,
                code="translation_timeout",
                message=f"Translation timed out after {timeout:.0f} s.",
            )
        except Exception as exc:
            return TranslationOutcome(
                status="failed",
                provider=provider.name,
                provider_type=provider.provider_type,
                code="translation_error",
                message=str(exc),
            )
        latency_ms = int((time.monotonic() - started) * 1000)
        translated = (translated or "").strip()
        if not translated:
            return TranslationOutcome(
                status="failed",
                provider=provider.name,
                provider_type=provider.provider_type,
                latency_ms=latency_ms,
                code="translation_error",
                message="Provider returned an empty translation.",
            )
        if provider.name == "argos":
            translated = refine_scientific_translation(text, translated, source_code, target_code)
        self._cache.set(provider.name, source_code, target_code, text, translated)
        return TranslationOutcome(
            status="complete",
            text=translated,
            provider=provider.name,
            provider_type=provider.provider_type,
            latency_ms=latency_ms,
        )


translation_manager = TranslationManager()
