"""Generate a Filipino/Taglish speech sample with gTTS (requires internet).

Usage: backend\\.venv\\Scripts\\python.exe scripts\\make_filipino_sample.py
"""
from pathlib import Path

from gtts import gTTS

TEXT = (
    "Magandang umaga sa inyong lahat. Ngayon aral natin ang Ohm's law. "
    "Ang voltage ay katumbas ng current times resistance. "
    "Mayroon bang may gustong magtanong?"
)
OUT_PATH = Path(__file__).resolve().parent / "samples" / "filipino_sample.mp3"


def main() -> None:
    last_error = None
    for lang in ("fil", "tl"):
        try:
            gTTS(TEXT, lang=lang).save(str(OUT_PATH))
            print(f"OK lang={lang} -> {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")
            return
        except Exception as error:
            last_error = error
    raise SystemExit(f"gTTS failed for fil/tl: {last_error}")


if __name__ == "__main__":
    main()