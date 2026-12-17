import asyncio

from app.services.translation.manager import translation_manager
from tests.helpers import StubTranslationProvider


def test_cold_translation_gets_initialization_budget(monkeypatch) -> None:
    provider = StubTranslationProvider(delay=0.04)
    provider.is_warm = False
    monkeypatch.setattr(translation_manager, "_provider", provider)
    monkeypatch.setattr(translation_manager, "_timeout", 0.01)
    monkeypatch.setattr(translation_manager, "_cold_timeout", 0.1)

    outcome = asyncio.run(translation_manager.translate("Voltage and resistance", "en", "tl"))

    assert outcome.status == "complete"
    assert outcome.text
