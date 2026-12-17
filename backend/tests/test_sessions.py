from app.models.events import ConceptHit
from app.services.context.store import ContextSegment, context_store
from app.storage import repository


def test_create_list_get_delete_session(client) -> None:
    created = client.post("/api/sessions", json={"subject": "Physics", "sourceLanguage": "en", "targetLanguage": "tl"})
    assert created.status_code == 201
    lecture_id = created.json()["id"]
    assert lecture_id.startswith("lec_")
    listing = client.get("/api/sessions").json()
    assert any(session["id"] == lecture_id for session in listing["sessions"])
    detail = client.get(f"/api/sessions/{lecture_id}").json()
    assert detail["session"]["subject"] == "Physics"
    assert detail["segments"] == []
    deleted = client.delete(f"/api/sessions/{lecture_id}")
    assert deleted.json()["deleted"] is True
    assert client.get(f"/api/sessions/{lecture_id}").status_code == 404


def test_missing_session_404(client) -> None:
    assert client.get("/api/sessions/lec_nope").status_code == 404
    assert client.delete("/api/sessions/lec_nope").status_code == 404


def test_save_and_fetch_question(client) -> None:
    lecture_id = client.post("/api/sessions", json={}).json()["id"]
    saved = client.post(
        f"/api/sessions/{lecture_id}/questions",
        json={"text": "What happens to the current?", "language": "en", "source": "template", "visualizationId": "ohms-law", "elementId": "resistor", "intent": "what_if", "approved": True},
    )
    assert saved.status_code == 200
    assert saved.json()["saved"] is True
    detail = client.get(f"/api/sessions/{lecture_id}").json()
    assert len(detail["questions"]) == 1
    assert detail["questions"][0]["text"] == "What happens to the current?"
    assert detail["questions"][0]["id"].startswith("q_")


def test_save_question_requires_text(client) -> None:
    lecture_id = client.post("/api/sessions", json={}).json()["id"]
    response = client.post(f"/api/sessions/{lecture_id}/questions", json={"language": "en"})
    assert response.status_code == 422


def test_save_visualization_validates(client) -> None:
    lecture_id = client.post("/api/sessions", json={}).json()["id"]
    saved = client.post(
        f"/api/sessions/{lecture_id}/visualizations",
        json={"visualizationId": "projectile-motion", "params": {"angle": 30, "velocity": 25}, "elementId": "trajectory"},
    )
    assert saved.status_code == 200
    config = saved.json()["config"]
    assert config["parameters"]["angle"] == 30
    assert config["parameters"]["velocity"] == 25
    assert config["elementId"] == "trajectory"
    detail = client.get(f"/api/sessions/{lecture_id}").json()
    assert len(detail["visualizations"]) == 1
    invalid = client.post(f"/api/sessions/{lecture_id}/visualizations", json={"visualizationId": "ohms-law", "params": {"voltage": -5}})
    assert invalid.status_code == 422
    unknown = client.post(f"/api/sessions/{lecture_id}/visualizations", json={"visualizationId": "time-machine", "params": {}})
    assert unknown.status_code == 422


def test_export_json_and_txt(client) -> None:
    lecture_id = client.post("/api/sessions", json={"subject": "Math"}).json()["id"]
    repository.insert_segment("seg_export_1", lecture_id, 0.0, 2.0, "Voltage equals current times resistance.", "en", "tl", "Katumbas ang boltahe.", "complete")
    json_export = client.get(f"/api/sessions/{lecture_id}/export?format=json").json()
    assert json_export["lecture"]["id"] == lecture_id
    assert json_export["segments"][0]["text"].startswith("Voltage")
    txt_export = client.get(f"/api/sessions/{lecture_id}/export?format=txt")
    assert txt_export.status_code == 200
    assert "Voltage equals current times resistance." in txt_export.text
    assert "Katumbas ang boltahe." in txt_export.text
    assert client.get(f"/api/sessions/{lecture_id}/export?format=pdf").status_code == 422


def test_reset_session_clears_data(client) -> None:
    lecture_id = client.post("/api/sessions", json={}).json()["id"]
    repository.insert_segment("seg_reset_1", lecture_id, 0.0, 1.0, "Hello class.", "en")
    client.post(f"/api/sessions/{lecture_id}/questions", json={"text": "Why?", "language": "en"})
    reset = client.post(f"/api/sessions/{lecture_id}/reset")
    assert reset.json()["reset"] is True
    detail = client.get(f"/api/sessions/{lecture_id}").json()
    assert detail["segments"] == []
    assert detail["questions"] == []


def test_context_reflects_store(client) -> None:
    context_store.start_lecture("lec_ctx_1", "en", "tl", "physics")
    segment = ContextSegment(id="seg_ctx_1", start=0.0, end=1.5, text="The voltage is five volts.", translated_text=None, source_language="en", target_language="tl", translation_status="pending", created_at="2026-01-01T00:00:00+00:00")
    context_store.add_segment(segment)
    hit = ConceptHit(id="ohms_law", label="Ohm's Law", category="physics", confidence=0.7, keywords=["voltage"], visualization_id="ohms-law")
    context_store.record_concept(hit, ["voltage"])
    response = client.get("/api/context")
    body = response.json()
    assert body["lectureId"] == "lec_ctx_1"
    assert body["subject"] == "physics"
    assert len(body["segments"]) == 1
    assert body["activeConcept"]["id"] == "ohms_law"
    assert "voltage" in body["terminology"]


def test_context_reset(client) -> None:
    context_store.start_lecture("lec_ctx_2", "en", "tl", None)
    reset = client.post("/api/context/reset")
    assert reset.json()["reset"] is True
    assert client.get("/api/context").json()["lectureId"] is None


def test_transcripts_pagination(client) -> None:
    lecture_id = client.post("/api/sessions", json={}).json()["id"]
    for index in range(3):
        repository.insert_segment(f"seg_tr_{index}", lecture_id, float(index), float(index) + 1, f"Segment number {index}.", "en", "tl", f"Salin {index}.", "complete")
    first_page = client.get(f"/api/transcripts?limit=2&lectureId={lecture_id}").json()
    assert len(first_page["items"]) == 2
    assert first_page["nextCursor"] is not None
    assert first_page["items"][0]["translatedText"]
    second_page = client.get(f"/api/transcripts?limit=2&lectureId={lecture_id}&cursor={first_page['nextCursor']}").json()
    assert len(second_page["items"]) >= 1
    first_ids = {item["id"] for item in first_page["items"]}
    second_ids = {item["id"] for item in second_page["items"]}
    assert first_ids.isdisjoint(second_ids)
    assert len(first_ids | second_ids) == 3