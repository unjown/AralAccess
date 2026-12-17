"""Record actual Argos scientific translation examples for review."""

import asyncio
import json
from pathlib import Path

from app.services.translation.manager import translation_manager
from app.services.translation.provider import get_translation_provider


EXAMPLES = [
    ("Voltage equals current times resistance in this circuit.", "en", "tl"),
    ("The current lesson covers Newton's laws.", "en", "tl"),
    ("A projectile has velocity and launch angle.", "en", "tl"),
    ("The quadratic function has a vertex and x intercept.", "en", "tl"),
    ("Bubble sort compares and swaps array elements.", "en", "tl"),
    ("Ang boltahe ay katumbas ng koryente na minumultiplika sa resistansiya.", "tl", "en"),
    ("Ang anggulo ng paglunsad ay nakaaapekto sa abot ng projectile.", "tl", "en"),
    ("Pinaghahambing at pinagpapalit ng bubble sort ang mga elemento ng array.", "tl", "en"),
]


async def main() -> None:
    provider = get_translation_provider()
    records = []
    for source, source_language, target_language in EXAMPLES:
        original = await asyncio.to_thread(provider.translate, source, source_language, target_language)
        refined = await translation_manager.translate(source, source_language, target_language)
        records.append({
            "source": source,
            "sourceLanguage": source_language,
            "targetLanguage": target_language,
            "argos": original,
            "refined": refined.text,
            "status": refined.status,
        })
    output = Path(__file__).resolve().parents[1] / "docs" / "SCIENTIFIC_TRANSLATION_EXAMPLES.json"
    output.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(records)} examples to {output}")


if __name__ == "__main__":
    asyncio.run(main())
