import json
import time
from dataclasses import dataclass, field
from typing import Optional

from app.core.config import get_settings
from app.models.events import ConceptHit
from app.services.concepts.dictionary import CONCEPT_BY_ID, ConceptMatch, detect_concepts, tokenize

MIN_WORDS_FOR_LLM = 10
REPLACE_MARGIN = 0.15
STALE_SECONDS = 60.0
STALE_MIN_CONFIDENCE = 0.5


def concept_hit_from_match(match: ConceptMatch) -> ConceptHit:
    return ConceptHit(
        id=match.concept_id,
        label=match.label_en,
        category=match.category,
        confidence=match.confidence,
        keywords=match.matched_keywords,
        visualization_id=match.visualization_id,
    )


@dataclass
class DetectionOutcome:
    matches: list[ConceptMatch] = field(default_factory=list)
    active: Optional[ConceptHit] = None
    changed: bool = False
    source: str = "dictionary"


class ConceptDetector:
    """Deterministic matching with hysteresis so isolated keywords cannot flap the active concept."""

    def __init__(self) -> None:
        self._active_id: Optional[str] = None
        self._active_confidence: float = 0.0
        self._active_since: float = 0.0
        self._last_llm_call: float = 0.0

    @property
    def active_id(self) -> Optional[str]:
        return self._active_id

    def consider(self, text: str) -> DetectionOutcome:
        matches = detect_concepts(text)
        if not matches:
            return DetectionOutcome(matches=[], active=self.active_hit(), changed=False)
        top = matches[0]
        now = time.monotonic()
        if self._active_id is None:
            self._activate(top, now)
            return DetectionOutcome(matches=matches, active=self.active_hit(), changed=True)
        if top.concept_id == self._active_id:
            self._active_confidence = max(self._active_confidence, top.confidence)
            return DetectionOutcome(matches=matches, active=self.active_hit(), changed=False)
        active_age = now - self._active_since
        stale = active_age > STALE_SECONDS and top.confidence >= STALE_MIN_CONFIDENCE
        stronger = top.confidence >= self._active_confidence + REPLACE_MARGIN
        if stronger or stale:
            self._activate(top, now)
            return DetectionOutcome(matches=matches, active=self.active_hit(), changed=True)
        return DetectionOutcome(matches=matches, active=self.active_hit(), changed=False)

    def reset(self) -> None:
        self._active_id = None
        self._active_confidence = 0.0
        self._active_since = 0.0

    def force_activate(self, match: ConceptMatch) -> None:
        self._activate(match, time.monotonic())

    def _activate(self, match: ConceptMatch, now: float) -> None:
        self._active_id = match.concept_id
        self._active_confidence = match.confidence
        self._active_since = now

    def active_hit(self) -> Optional[ConceptHit]:
        if self._active_id is None:
            return None
        concept = CONCEPT_BY_ID.get(self._active_id)
        if concept is None:
            return None
        return ConceptHit(
            id=concept.id,
            label=concept.label_en,
            category=concept.category,
            confidence=self._active_confidence,
            keywords=[],
            visualization_id=concept.visualization_id,
        )

_llm_classifier: Optional["LlmConceptClassifier"] = None


class LlmConceptClassifier:
    """Optional NVIDIA-backed classifier, only when deterministic matching finds nothing."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._last_call = 0.0

    @property
    def enabled(self) -> bool:
        return self._settings.concept_llm_enabled and bool(self._settings.nvidia_api_key)

    def cooldown_active(self) -> bool:
        return (time.monotonic() - self._last_call) < self._settings.concept_llm_cooldown_seconds

    def classify(self, text: str) -> list[ConceptMatch]:
        if not self.enabled or self.cooldown_active():
            return []
        if len(tokenize(text)) < MIN_WORDS_FOR_LLM:
            return []
        self._last_call = time.monotonic()
        from openai import OpenAI

        concept_list = "; ".join(
            f"{c.id}: {c.label_en}" for c in CONCEPT_BY_ID.values()
        )
        system_prompt = (
            "You classify classroom speech into exactly one of these concepts:\n"
            f"{concept_list}\n\n"
            "Reply with strict JSON only, no markdown: "
            '{"concepts": [{"id": "<concept id>", "confidence": <0..1>, "evidence": ["<keyword or phrase>"]}]}. '
            "Use at most 2 concepts. Use an empty list if none match."
        )
        try:
            client = OpenAI(
                api_key=self._settings.nvidia_api_key,
                base_url=self._settings.nvidia_base_url,
                timeout=self._settings.llm_timeout_seconds,
            )
            completion = client.chat.completions.create(
                model=self._settings.nvidia_chat_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text[:2000]},
                ],
                max_tokens=200,
                temperature=0.0,
            )
            raw = (completion.choices[0].message.content or "").strip()
            if raw.startswith("```"):
                raw = raw.strip("`")
                if raw.lower().startswith("json"):
                    raw = raw[4:]
            payload = json.loads(raw)
            results: list[ConceptMatch] = []
            for item in payload.get("concepts", [])[:2]:
                concept_id = str(item.get("id", ""))
                concept = CONCEPT_BY_ID.get(concept_id)
                if concept is None:
                    continue
                confidence = float(item.get("confidence", 0.5))
                confidence = max(0.0, min(0.9, confidence))
                evidence = [str(e) for e in item.get("evidence", [])][:5]
                results.append(
                    ConceptMatch(
                        concept_id=concept.id,
                        label_en=concept.label_en,
                        label_tl=concept.label_tl,
                        category=concept.category,
                        confidence=round(confidence, 2),
                        matched_keywords=evidence,
                        visualization_id=concept.visualization_id,
                    )
                )
            return results
        except Exception:
            return []


def get_llm_classifier() -> LlmConceptClassifier:
    global _llm_classifier
    if _llm_classifier is None:
        _llm_classifier = LlmConceptClassifier()
    return _llm_classifier


concept_detector = ConceptDetector()


def detect_for_text(text: str, use_llm_fallback: bool = True) -> DetectionOutcome:
    """Detect concepts for one finalized text. Deterministic first; LLM only if empty and allowed."""
    outcome = concept_detector.consider(text)
    if outcome.matches or not use_llm_fallback:
        return outcome
    classifier = get_llm_classifier()
    llm_matches = classifier.classify(text)
    if not llm_matches:
        return outcome
    outcome.matches = llm_matches
    outcome.source = "llm"
    if concept_detector.active_id is None:
        concept_detector.force_activate(llm_matches[0])
        outcome.active = concept_detector.active_hit()
        outcome.changed = True
    return outcome