from app.models.events import ConceptHit, utc_now_iso
from app.services.context.store import ContextSegment, context_store


def test_basic_vocabulary_english(client) -> None:
    response = client.get("/api/aac/vocabulary?language=en")
    assert response.status_code == 200
    body = response.json()
    ids = {record["id"] for record in body["records"]}
    assert {"basic_yes", "basic_no", "basic_help", "basic_repeat", "basic_stop"} <= ids
    assert {"qw_why", "qw_what", "qw_how", "qw_when"} <= ids
    assert {"comp_understand", "comp_confused", "comp_difficult", "comp_explain"} <= ids
    labels = {record["id"]: record["label"] for record in body["records"]}
    assert labels["basic_yes"] == "Yes"
    assert labels["qw_why"] == "Why"
    assert set(body["categories"]) >= {"basic", "question_word", "comprehension"}
    for record in body["records"]:
        assert record["language"] == "en"
        assert record["category"] in ("basic", "question_word", "comprehension", "lesson_terminology", "concept", "component")


def test_basic_vocabulary_filipino(client) -> None:
    response = client.get("/api/aac/vocabulary?language=tl")
    body = response.json()
    labels = {record["id"]: record["label"] for record in body["records"]}
    assert labels["basic_yes"] == "Oo"
    assert labels["basic_help"] == "Tulong"
    assert labels["qw_why"] == "Bakit"


def test_lesson_context_enriches_vocabulary(client) -> None:
    context_store.start_lecture("lec_test_aac", "en", "tl", "physics")
    hit = ConceptHit(id="ohms_law", label="Ohm's Law and Electrical Circuits", category="physics", confidence=0.8, keywords=["voltage"], visualization_id="ohms-law")
    context_store.record_concept(hit, ["voltage", "resistance"])
    context_store.set_active_visualization({"visualizationId": "ohms-law", "concept": "electricalResistance", "parameters": {}})
    response = client.get("/api/aac/vocabulary?language=tl")
    body = response.json()
    ids = {record["id"] for record in body["records"]}
    assert "concept_ohms_law" in ids
    assert any(record["category"] == "lesson_terminology" for record in body["records"])
    assert any(record["category"] == "component" for record in body["records"])
    assert "comp_ohms-law_resistor" in ids
    assert "lec_test_aac" == body["lectureId"]


def test_keyword_filter(client) -> None:
    context_store.start_lecture("lec_test_aac2", "en", "tl", None)
    hit = ConceptHit(id="ohms_law", label="Ohm's Law", category="physics", confidence=0.8, keywords=[], visualization_id="ohms-law")
    context_store.record_concept(hit, [])
    context_store.set_active_visualization({"visualizationId": "ohms-law"})
    response = client.get("/api/aac/vocabulary?language=en&keywords=voltage")
    body = response.json()
    categories = {record["category"] for record in body["records"]}
    assert "basic" in categories
    terminology = [record for record in body["records"] if record["category"] == "lesson_terminology"]
    assert all("voltage" in record["label"].lower() for record in terminology)


def test_unknown_language_defaults_to_english(client) -> None:
    response = client.get("/api/aac/vocabulary?language=de")
    assert response.json()["language"] == "en"