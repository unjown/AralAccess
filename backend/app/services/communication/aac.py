from typing import Optional

from app.models.schemas import AacRecord
from app.services.context.store import context_store
from app.services.visualization import registry

BASIC_RECORDS = [
    ("basic_yes", "Yes", "Oo", "icon-check"),
    ("basic_no", "No", "Hindi", "icon-x"),
    ("basic_help", "Help", "Tulong", "icon-help"),
    ("basic_repeat", "Repeat", "Ulitin", "icon-repeat"),
    ("basic_stop", "Stop", "Itigil", "icon-stop"),
]

QUESTION_WORD_RECORDS = [
    ("qw_why", "Why", "Bakit", "icon-why"),
    ("qw_what", "What", "Ano", "icon-what"),
    ("qw_how", "How", "Paano", "icon-how"),
    ("qw_when", "When", "Kailan", "icon-when"),
]

COMPREHENSION_RECORDS = [
    ("comp_understand", "I understand", "Naiintindihan ko", "icon-check"),
    ("comp_confused", "I am confused", "Kalito ako", "icon-question"),
    ("comp_difficult", "This is difficult", "Mahirap ito", "icon-struggle"),
    ("comp_explain", "Please explain", "Pakiipaliwanag", "icon-book"),
]


def _label(language: str, english: str, filipino: str) -> str:
    return english if language == "en" else filipino


def build_vocabulary(
    language: str,
    concept_id: Optional[str] = None,
    keywords: Optional[list[str]] = None,
) -> list[AacRecord]:
    records: list[AacRecord] = []
    for record_id, english, filipino, icon in BASIC_RECORDS:
        records.append(AacRecord(id=record_id, label=_label(language, english, filipino), category="basic", icon_id=icon, language=language))
    for record_id, english, filipino, icon in QUESTION_WORD_RECORDS:
        records.append(AacRecord(id=record_id, label=_label(language, english, filipino), category="question_word", icon_id=icon, language=language))
    for record_id, english, filipino, icon in COMPREHENSION_RECORDS:
        records.append(AacRecord(id=record_id, label=_label(language, english, filipino), category="comprehension", icon_id=icon, language=language))

    state = context_store.active
    resolved_concept = concept_id
    if resolved_concept is None and state is not None and state.active_concept is not None:
        resolved_concept = state.active_concept.id
    if resolved_concept:
        records.append(
            AacRecord(
                id=f"concept_{resolved_concept}",
                label=resolved_concept.replace("_", " ").title(),
                category="concept",
                icon_id="icon-concept",
                language=language,
                related_concept=resolved_concept,
            )
        )

    visualization = None
    active_visualization = context_store.active_visualization_config()
    if active_visualization:
        visualization_id = active_visualization.get("visualizationId") or active_visualization.get("visualization_id")
        if visualization_id:
            visualization = registry.get_visualization(str(visualization_id))
    if visualization is None and resolved_concept:
        visualization = registry.visualization_for_concept(resolved_concept)

    terminology_key = "en" if language == "en" else "tl"
    if visualization is not None:
        for term in visualization.terminology.get(terminology_key, ()):
            records.append(
                AacRecord(
                    id=f"term_{term.replace(' ', '_')}",
                    label=term,
                    category="lesson_terminology",
                    icon_id="icon-term",
                    language=language,
                    related_concept=visualization.concept,
                )
            )
        for element in visualization.elements:
            label = element.label_en if language == "en" else element.label_tl
            records.append(
                AacRecord(
                    id=f"comp_{visualization.id}_{element.id}",
                    label=label,
                    category="component",
                    icon_id="icon-component",
                    language=language,
                    related_concept=visualization.concept,
                )
            )

    if keywords:
        lowered = [k.lower().strip() for k in keywords if k and k.strip()]
        if lowered:
            filtered = []
            for record in records:
                if record.category in ("basic", "question_word", "comprehension"):
                    filtered.append(record)
                    continue
                haystack = f"{record.label} {record.id}".lower()
                if any(k in haystack for k in lowered):
                    filtered.append(record)
            records = filtered
    return records