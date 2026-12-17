from app.services.translation.science_glossary import refine_scientific_translation


def test_electrical_current_is_corrected_only_in_electrical_context() -> None:
    wrong = "Ang Voltage ay katumbas ng kasalukuyang mga panahon ng paglaban sa sirkitong ito."
    source = "Voltage equals current times resistance in this circuit."
    result = refine_scientific_translation(source, wrong, "en", "tl")
    assert "koryente" in result
    assert "resistansiya" in result
    assert "minumultiplika" in result
    ordinary = refine_scientific_translation("The current lesson covers Newton's laws.", "Ang kasalukuyang aralin ay tungkol kay Newton.", "en", "tl")
    assert "kasalukuyang aralin" in ordinary


def test_projectile_math_and_sorting_corrections_are_contextual() -> None:
    assert "bilis" in refine_scientific_translation("A projectile has velocity.", "May alun - alon ang projectile.", "en", "tl")
    assert "x-intercept" in refine_scientific_translation("The quadratic function has an x intercept.", "May x interception ang function.", "en", "tl")
    assert "Bubble sort" in refine_scientific_translation("Bubble sort compares values.", "Bubble ang uri ay naghahambing.", "en", "tl")
    assert "swaps" in refine_scientific_translation("Pinaghahambing at pinagpapalit ng bubble sort ang array.", "Bubble sort compares and replaces the array.", "tl", "en")
    sorted_sentence = refine_scientific_translation(
        "Bubble sort compares and swaps array elements.",
        "Bubble ang uri at nagpapalitan ng iba't ibang elemento.",
        "en", "tl",
    )
    assert "naghahambing" in sorted_sentence and "nagpapalit" in sorted_sentence


def test_formula_is_retained_without_replacing_original_text() -> None:
    source = "Ohm's law is I = V/R."
    assert "I = V/R" in refine_scientific_translation(source, "Ang batas ni Ohm.", "en", "tl")
    assert source == "Ohm's law is I = V/R."
