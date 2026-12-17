"""Conservative corrections for known local-model scientific term errors."""

import re


def refine_scientific_translation(source: str, translated: str, source_language: str, target_language: str) -> str:
    if not translated or source_language == target_language:
        return translated
    result = translated
    source_lower = source.lower()
    electrical = bool(re.search(r"\b(ohm|voltage|boltahe|resistan|resistor|circuit|sirkito|koryente)\w*\b", source_lower))
    projectile = bool(re.search(r"\b(projectile|trajectory|launch angle|anggulo ng paglunsad|velocity|bilis|gravity|grabidad)\b", source_lower))
    functions = bool(re.search(r"\b(quadratic|function|vertex|intercept|parabola)\b", source_lower))
    sorting = bool(re.search(r"\b(bubble sort|sorting|array|pagsasaayos|pinaghahambing|pinagpapalit)\b", source_lower))
    if source_language == "en" and target_language == "tl":
        if electrical and re.search(r"\bcurrent\s+times\s+resistance\b", source_lower):
            result = re.sub(
                r"\bkasalukuyang\s+(?:mga\s+)?panahon\s+ng\s+paglaban\b",
                "koryente na minumultiplika sa resistansiya",
                result,
                flags=re.IGNORECASE,
            )
        if electrical and re.search(r"\bcurrent\b", source_lower):
            result = re.sub(r"\bkasalukuyang\s+(?:mga\s+)?panahon\b", "koryente", result, flags=re.IGNORECASE)
            result = re.sub(r"\bkasalukuyan\b", "koryente", result, flags=re.IGNORECASE)
        if electrical and "resistance" in source_lower:
            result = re.sub(r"\bpaglaban\b", "resistansiya", result, flags=re.IGNORECASE)
        if projectile and "velocity" in source_lower:
            result = re.sub(r"\balun\s*-\s*alon\b", "bilis", result, flags=re.IGNORECASE)
        if projectile and "launch angle" in source_lower:
            result = re.sub(r"\bnaglulunsad ng anggulo\b", "anggulo ng paglunsad", result, flags=re.IGNORECASE)
        if functions and "x intercept" in source_lower:
            result = re.sub(r"\bx interception\b", "x-intercept", result, flags=re.IGNORECASE)
        if sorting and "bubble sort" in source_lower:
            result = re.sub(r"\bBubble ang uri\b", "Bubble sort", result, flags=re.IGNORECASE)
        if sorting and "compares and swaps array elements" in source_lower:
            result = re.sub(
                r"Bubble sort at nagpapalitan ng iba't ibang elemento",
                "Ang bubble sort ay naghahambing at nagpapalit ng mga elemento ng array",
                result,
                flags=re.IGNORECASE,
            )
    elif source_language == "tl" and target_language == "en":
        if electrical and "boltahe" in source_lower:
            result = re.sub(r"\bthe volt\b", "The voltage", result, flags=re.IGNORECASE)
        if electrical and "minumultiplika sa resistansiya" in source_lower:
            result = re.sub(
                r"\bthat is detected in resistance\b",
                "multiplied by resistance",
                result,
                flags=re.IGNORECASE,
            )
        if projectile and "anggulo ng paglunsad" in source_lower:
            result = re.sub(r"\bangle of landing\b", "launch angle", result, flags=re.IGNORECASE)
        if projectile and "abot" in source_lower:
            result = re.sub(r"\bthe size of the projectile\b", "the projectile's range", result, flags=re.IGNORECASE)
        if functions and "vertex" in source_lower:
            result = re.sub(r"\badvertising\b", "vertex", result, flags=re.IGNORECASE)
        if sorting and "pinagpapalit" in source_lower:
            result = re.sub(r"\breplaces\b", "swaps", result, flags=re.IGNORECASE)
    formulas = re.findall(r"\b[A-Za-z]\s*=\s*[A-Za-z0-9]+(?:\s*[+*/−-]\s*[A-Za-z0-9]+)+", source)
    for formula in formulas:
        normalized = re.sub(r"\s+", "", formula)
        if normalized.lower() not in re.sub(r"\s+", "", result).lower():
            result += f" ({formula.strip()})"
    return result
