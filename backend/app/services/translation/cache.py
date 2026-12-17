import hashlib
from collections import OrderedDict
from typing import Optional


class TranslationCache:
    """Bounded LRU cache keyed by (provider, source, target, sha1(text))."""

    def __init__(self, maxsize: int = 1024):
        self._maxsize = max(1, maxsize)
        self._store: OrderedDict[str, str] = OrderedDict()

    @staticmethod
    def make_key(provider: str, source: str, target: str, text: str) -> str:
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
        return f"{provider}|{source}|{target}|{digest}"

    def get(self, provider: str, source: str, target: str, text: str) -> Optional[str]:
        key = self.make_key(provider, source, target, text)
        value = self._store.get(key)
        if value is not None:
            self._store.move_to_end(key)
        return value

    def set(self, provider: str, source: str, target: str, text: str, translated: str) -> None:
        key = self.make_key(provider, source, target, text)
        self._store[key] = translated
        self._store.move_to_end(key)
        while len(self._store) > self._maxsize:
            self._store.popitem(last=False)

    def __len__(self) -> int:
        return len(self._store)