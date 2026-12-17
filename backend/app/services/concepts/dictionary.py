import re
from dataclasses import dataclass, field

_TOKEN_RE = re.compile(r"[a-z]+")


@dataclass(frozen=True)
class ConceptDefinition:
    id: str
    label_en: str
    label_tl: str
    category: str
    keywords: tuple[str, ...]
    visualization_id: str | None = None
    optional: bool = False


@dataclass
class ConceptMatch:
    concept_id: str
    label_en: str
    label_tl: str
    category: str
    confidence: float
    matched_keywords: list[str] = field(default_factory=list)
    visualization_id: str | None = None


CONCEPTS: tuple[ConceptDefinition, ...] = (
    ConceptDefinition(
        id="ohms_law",
        label_en="Ohm's Law and Electrical Circuits",
        label_tl="Batay ni Ohm at mga Sirkitong Elektrikal",
        category="physics",
        visualization_id="ohms-law",
        keywords=(
            "resistance", "resistor", "resistors", "resist", "ohm", "ohms", "ohm's",
            "current", "voltage", "volt", "volts", "ampere", "amperes", "amps",
            "circuit", "circuits", "sirkit", "battery", "batteries",
            "alitan", "boltahe", "koryente", "kabaterya", "elektrisidad",
        ),
    ),
    ConceptDefinition(
        id="projectile_motion",
        label_en="Projectile Motion",
        label_tl="Galaw ng Proyektil",
        category="physics",
        visualization_id="projectile-motion",
        keywords=(
            "projectile", "projectiles", "trajectory", "parabolic", "range", "launch",
            "angle", "angles", "gravity", "velocity", "thrown", "proyektil",
            "tulak", "abot", "anggulo", "grabidad", "bilis",
        ),
    ),
    ConceptDefinition(
        id="newtons_laws",
        label_en="Newton's Laws of Motion",
        label_tl="Mga Batay ni Newton tungkol sa Galaw",
        category="physics",
        visualization_id="newtons-laws",
        keywords=(
            "newton", "newtons", "force", "forces", "mass", "acceleration", "motion",
            "inertia", "friction", "momentum", "puwersa", "masa", "akselerasyon",
            "galaw", "innersya", "first law", "second law", "third law", "batay ni newton",
        ),
    ),
    ConceptDefinition(
        id="mathematical_functions",
        label_en="Mathematical Functions and Graphs",
        label_tl="Mga Punyong Matematikal at Graph",
        category="math",
        visualization_id="math-functions",
        keywords=(
            "function", "functions", "quadratic", "parabola", "linear", "sine",
            "cosine", "cubic", "polynomial", "equation", "graph", "graphs",
            "slope", "intercept", "vertex", "root", "roots", "coefficient",
            "punyon", "ekwasyon", "ugat", "salik",
        ),
    ),
    ConceptDefinition(
        id="sorting_algorithms",
        label_en="Sorting Algorithms",
        label_tl="Mga Algoritmo sa Pagsasaayos",
        category="cs",
        visualization_id="sorting-algorithms",
        keywords=(
            "sorting", "sort", "sorted", "bubble", "insertion", "selection", "quick",
            "algorithm", "algorithms", "comparison", "compare", "swap", "array",
            "complexity", "pagsasaayos", "ihanay",
        ),
    ),
    ConceptDefinition(
        id="logic_gates",
        label_en="Logic Gates",
        label_tl="Mga Logic Gate",
        category="cs",
        optional=True,
        keywords=(
            "logic gate", "logic gates", "nand", "nor", "xor", "inverter",
            "truth table", "boolean", "and gate", "or gate", "not gate",
            "digital logic", "flip-flop",
        ),
    ),
    ConceptDefinition(
        id="wave_interference",
        label_en="Wave Interference",
        label_tl="Interperensya ng mga Alon",
        category="physics",
        optional=True,
        keywords=(
            "wave", "waves", "interference", "constructive", "destructive",
            "amplitude", "wavelength", "frequency", "reflection", "diffraction",
            "alon", "daluyong",
        ),
    ),
    ConceptDefinition(
        id="molecular_structures",
        label_en="Molecular Structures",
        label_tl="Istruktura ng mga Molekula",
        category="chemistry",
        optional=True,
        keywords=(
            "molecule", "molecules", "molecular", "atom", "atoms", "bond",
            "bonding", "compound", "chemical", "formula", "periodic", "electron",
            "molekula", "kimikal",
        ),
    ),
)

CONCEPT_BY_ID = {concept.id: concept for concept in CONCEPTS}


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _keyword_matched(keyword: str, normalized: str, tokens: set[str]) -> bool:
    if " " in keyword:
        return keyword in normalized
    if keyword in tokens:
        return True
    if len(keyword) >= 3:
        for token in tokens:
            if token != keyword and token.startswith(keyword) and len(token) <= len(keyword) + 3:
                return True
    return False


def detect_concepts(text: str, top_k: int = 3) -> list[ConceptMatch]:
    normalized = text.lower()
    tokens = set(tokenize(text))
    matches: list[ConceptMatch] = []
    for concept in CONCEPTS:
        matched = [kw for kw in concept.keywords if _keyword_matched(kw, normalized, tokens)]
        if not matched:
            continue
        distinct = len(matched)
        confidence = min(0.98, 0.35 + 0.15 * distinct)
        matches.append(
            ConceptMatch(
                concept_id=concept.id,
                label_en=concept.label_en,
                label_tl=concept.label_tl,
                category=concept.category,
                confidence=round(confidence, 2),
                matched_keywords=matched,
                visualization_id=concept.visualization_id,
            )
        )
    matches.sort(key=lambda m: m.confidence, reverse=True)
    return matches[:top_k]