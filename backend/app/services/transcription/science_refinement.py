"""Conservative caption correction using nearby scientific evidence."""

import re


_ELECTRICAL_CUE = re.compile(r"\b(voltage|volt|boltahe|resistance|resistor|circuit|sirkito|battery|baterya|electric|koryente)\b", re.IGNORECASE)
_OHMS_MISHEARING = re.compile(r"\b(?:arms?|arm's|oms?|omes?)\s+law\b", re.IGNORECASE)


def refine_scientific_caption(raw_text: str, recent_text: list[str] | None = None) -> str:
    context = " ".join([*(recent_text or []), raw_text])
    if not _ELECTRICAL_CUE.search(context):
        return raw_text
    return _OHMS_MISHEARING.sub("Ohm's law", raw_text)
