import time


class StubTranslationProvider:
    """Deterministic in-process translation stand-in for unit tests."""

    name = "stub"
    provider_type = "local"

    def __init__(self, delay: float = 0.0, fail: bool = False):
        self.delay = delay
        self.fail = fail
        self.calls: list[tuple[str, str, str]] = []

    def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            raise RuntimeError("stub provider failure")
        self.calls.append((text, source_lang, target_lang))
        return f"[{target_lang}] {text}"

    def is_available(self) -> bool:
        return True

    def supports(self, source_lang: str, target_lang: str) -> bool:
        return True

    def installed_pairs(self) -> list[dict[str, str]]:
        return []

    def note(self) -> str | None:
        return None