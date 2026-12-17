import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Optional

from app.core.config import get_settings
from app.models.events import ConceptHit, utc_now_iso
from app.storage import repository


@dataclass
class ContextSegment:
    id: str
    start: float
    end: float
    text: str
    translated_text: Optional[str]
    source_language: str
    target_language: Optional[str]
    translation_status: str
    created_at: str


@dataclass
class LectureContextState:
    lecture_id: str
    created_at: str
    updated_at: str
    source_language: str
    target_language: str
    subject: Optional[str]
    segments: deque
    recent_concepts: deque = field(default_factory=lambda: deque(maxlen=10))
    terminology: set = field(default_factory=set)
    selected_element: Optional[dict[str, Any]] = None
    active_visualization: Optional[dict[str, Any]] = None
    recent_questions: deque = field(default_factory=lambda: deque(maxlen=10))
    active_concept: Optional[ConceptHit] = None


class ContextStore:
    """Bounded rolling context for the active lecture. Persisted through the repository."""

    def __init__(self) -> None:
        self._state: Optional[LectureContextState] = None
        self._standalone_visualization: Optional[dict[str, Any]] = None
        self._standalone_element: Optional[dict[str, Any]] = None

    @property
    def active(self) -> Optional[LectureContextState]:
        return self._state

    def active_visualization_config(self) -> Optional[dict[str, Any]]:
        if self._state is not None and self._state.active_visualization:
            return self._state.active_visualization
        return self._standalone_visualization

    def selected_element_value(self) -> Optional[dict[str, Any]]:
        if self._state is not None and self._state.selected_element:
            return self._state.selected_element
        return self._standalone_element

    def start_lecture(self, lecture_id: str, source_language: str, target_language: str, subject: Optional[str] = None) -> LectureContextState:
        now = utc_now_iso()
        settings = get_settings()
        self._state = LectureContextState(
            lecture_id=lecture_id,
            created_at=now,
            updated_at=now,
            source_language=source_language,
            target_language=target_language,
            subject=subject,
            segments=deque(maxlen=settings.context_window_segments),
        )
        return self._state

    def attach_existing(self, lecture_id: str) -> Optional[LectureContextState]:
        row = repository.get_lecture(lecture_id)
        if row is None:
            return None
        settings = get_settings()
        self._state = LectureContextState(
            lecture_id=row["id"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            source_language=row["source_language"],
            target_language=row["target_language"],
            subject=row["subject"],
            segments=deque(maxlen=settings.context_window_segments),
        )
        for segment in repository.get_segments(lecture_id):
            self._state.segments.append(_segment_from_row(segment))
        return self._state

    def reset(self) -> None:
        self._state = None
        self._standalone_visualization = None
        self._standalone_element = None

    def touch(self) -> None:
        if self._state is not None:
            self._state.updated_at = utc_now_iso()

    def add_segment(self, segment: ContextSegment) -> None:
        if self._state is None:
            return
        self._state.segments.append(segment)
        self.touch()

    def update_segment_translation(self, segment_id: str, translated_text: str) -> None:
        if self._state is None:
            return
        for segment in self._state.segments:
            if segment.id == segment_id:
                segment.translated_text = translated_text
                segment.translation_status = "complete"
                break

    def record_concept(self, hit: ConceptHit, matched_keywords: list[str]) -> None:
        if self._state is None:
            return
        self._state.recent_concepts.append((hit, time.monotonic()))
        self._state.active_concept = hit
        self._state.terminology.update(matched_keywords)
        if self._state.subject is None and hit.category:
            self._state.subject = hit.category
        self.touch()

    def set_subject(self, subject: str) -> None:
        if self._state is not None:
            self._state.subject = subject
            self.touch()

    def set_selected_element(self, visualization_id: str, element: dict[str, Any]) -> None:
        value = {"visualizationId": visualization_id, **element}
        self._standalone_element = value
        if self._state is not None:
            self._state.selected_element = value
            self.touch()

    def set_active_visualization(self, config: dict[str, Any]) -> None:
        self._standalone_visualization = config
        if self._state is not None:
            self._state.active_visualization = config
            self.touch()

    def add_question(self, text: str) -> None:
        if self._state is None:
            return
        self._state.recent_questions.append(text)
        self.touch()

    def rolling_prompt_context(self, max_segments: Optional[int] = None, max_chars: Optional[int] = None) -> str:
        """Bounded text block for LLM prompts. Never sends the full lecture."""
        if self._state is None:
            return ""
        settings = get_settings()
        max_segments = max_segments or settings.llm_context_segments
        max_chars = max_chars or settings.llm_context_max_chars
        lines: list[str] = []
        segments = list(self._state.segments)[-max_segments:]
        for segment in segments:
            translated = f" [tl: {segment.translated_text}]" if segment.translated_text else ""
            lines.append(f"[{segment.start:.1f}s-{segment.end:.1f}s] {segment.text}{translated}")
        header_parts = []
        if self._state.subject:
            header_parts.append(f"subject: {self._state.subject}")
        if self._state.active_concept:
            header_parts.append(f"active concept: {self._state.active_concept.id} ({self._state.active_concept.label})")
        if self._state.selected_element:
            header_parts.append(f"selected element: {self._state.selected_element.get('label', '')}")
        header = "; ".join(header_parts)
        body = "\n".join(lines)
        if header:
            body = f"({header})\n{body}"
        if len(body) > max_chars:
            body = body[-max_chars:]
        return body

    def recent_segment_references(self, max_segments: Optional[int] = None) -> list[dict[str, Any]]:
        if self._state is None:
            return []
        settings = get_settings()
        max_segments = max_segments or settings.llm_context_segments
        return [
            {"segment_id": s.id, "start": s.start, "end": s.end, "text": s.text}
            for s in list(self._state.segments)[-max_segments:]
        ]


def _segment_from_row(row: dict[str, Any]) -> ContextSegment:
    return ContextSegment(
        id=row["id"],
        start=row["start"],
        end=row["end"],
        text=row["text"],
        translated_text=row["translated_text"],
        source_language=row["source_language"],
        target_language=row["target_language"],
        translation_status=row["translation_status"],
        created_at=row["created_at"],
    )


context_store = ContextStore()