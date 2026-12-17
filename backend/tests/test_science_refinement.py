from app.services.transcription.science_refinement import refine_scientific_caption


def test_arms_law_requires_electrical_evidence() -> None:
    assert refine_scientific_caption("Arms law explains the circuit.") == "Ohm's law explains the circuit."
    assert refine_scientific_caption("Arms law", ["The battery has twelve volts."]) == "Ohm's law"
    assert refine_scientific_caption("Arms law is about the human body.") == "Arms law is about the human body."


def test_refinement_does_not_change_unrelated_words() -> None:
    raw = "The current lesson discusses Newton's laws."
    assert refine_scientific_caption(raw, ["Voltage was mentioned earlier."]) == raw
