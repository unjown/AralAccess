"""Translate sample sentences through the production ArgosTranslationProvider; record latency.

Requires: scripts\\install_argos_models.py run first.
Usage: backend\\.venv\\Scripts\\python.exe scripts\\translate_sample.py
"""
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.translation.provider import ArgosTranslationProvider  # noqa: E402

SENTENCES = [
    ("en", "tl", "Good morning class. Today we will learn about Ohm's law."),
    ("tl", "en", "Magandang umaga sa inyong lahat. Ngayon aral natin ang Ohm's law."),
    ("en", "tl", "Voltage equals current times resistance."),
    ("tl", "en", "Ang voltage ay katumbas ng current times resistance."),
]


def main() -> None:
    provider = ArgosTranslationProvider()
    for source, target, text in SENTENCES:
        start = time.perf_counter()
        try:
            result = provider.translate(text, source, target)
            elapsed = time.perf_counter() - start
            print(f"{source}->{target} ({elapsed:.3f}s)")
            print(f"  in:  {text}")
            print(f"  out: {result}")
        except Exception as error:
            print(f"{source}->{target} FAILED: {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()