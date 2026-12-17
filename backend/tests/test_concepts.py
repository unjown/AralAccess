import time

from app.services.concepts.detector import ConceptDetector, concept_hit_from_match, detect_for_text
from app.services.concepts.dictionary import CONCEPT_BY_ID, detect_concepts


def test_english_ohms_example() -> None:
    matches = detect_concepts("The resistance of this resistor is 100 ohms and the voltage is 5 volts.")
    assert matches
    assert matches[0].concept_id == "ohms_law"
    assert matches[0].visualization_id == "ohms-law"
    assert "resistance" in matches[0].matched_keywords


def test_filipino_newtons_example() -> None:
    matches = detect_concepts("Ang puwersa ay katumbas ng masa times akselerasyon sabi ni Newton.")
    assert matches
    assert matches[0].concept_id == "newtons_laws"


def test_taglish_mixed_example() -> None:
    matches = detect_concepts("Ang resistance ng circuit ay 100 ohms at ang voltage ay 5 volts lang.")
    assert matches
    assert matches[0].concept_id == "ohms_law"


def test_projectile_example() -> None:
    matches = detect_concepts("The projectile follows a trajectory and the launch angle affects the range.")
    assert matches[0].concept_id == "projectile_motion"


def test_math_example() -> None:
    matches = detect_concepts("A quadratic function makes a parabola with a vertex and roots.")
    assert matches[0].concept_id == "mathematical_functions"


def test_sorting_example() -> None:
    matches = detect_concepts("Bubble sort compares two elements and swaps them if they are out of order.")
    assert matches[0].concept_id == "sorting_algorithms"


def test_generic_text_has_no_concept() -> None:
    matches = detect_concepts("Good morning class, how are you doing today? Let us begin.")
    assert matches == []


def test_confidence_reflects_evidence() -> None:
    weak = detect_concepts("Discuss the voltage.")
    strong = detect_concepts("Voltage, current, resistance, circuit and battery all matter here.")
    assert weak[0].confidence < strong[0].confidence
    assert len(strong[0].matched_keywords) > len(weak[0].matched_keywords)


def test_hysteresis_blocks_weak_switch() -> None:
    detector = ConceptDetector()
    first = detector.consider("Voltage, current, resistance, circuit and battery are involved.")
    assert first.changed and first.active.id == "ohms_law"
    second = detector.consider("Maybe a parabola.")
    assert not second.changed
    assert second.active.id == "ohms_law"


def test_hysteresis_allows_strong_switch() -> None:
    detector = ConceptDetector()
    detector.consider("Discuss the voltage.")
    strong = detector.consider("A quadratic function makes a parabola with vertex, roots, slope and intercept on the graph.")
    assert strong.changed
    assert strong.active.id == "mathematical_functions"


def test_hysteresis_stale_active_switches() -> None:
    detector = ConceptDetector()
    detector.consider("Voltage, current, resistance, circuit and battery are involved.")
    detector._active_since = time.monotonic() - 120
    switched = detector.consider("Maybe a parabola is involved here.")
    assert switched.changed
    assert switched.active.id == "mathematical_functions"


def test_detect_for_text_no_llm_when_dictionary_matches() -> None:
    outcome = detect_for_text("The resistance and voltage of the circuit.", use_llm_fallback=True)
    assert outcome.source == "dictionary"
    assert outcome.matches[0].concept_id == "ohms_law"


def test_concept_hit_mapping() -> None:
    matches = detect_concepts("Voltage and current in the circuit.")
    hit = concept_hit_from_match(matches[0])
    assert hit.id == "ohms_law"
    assert hit.category == "physics"
    assert hit.visualization_id == "ohms-law"


def test_all_initial_concepts_registered() -> None:
    for concept_id in ("ohms_law", "projectile_motion", "newtons_laws", "mathematical_functions", "sorting_algorithms"):
        assert concept_id in CONCEPT_BY_ID