import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Unit tests must never reach the network; template paths only."""
    monkeypatch.setattr(get_settings(), "nvidia_api_key", "")


def test_ohms_what_if_english(client) -> None:
    response = client.post(
        "/api/questions",
        json={"visualizationId": "ohms-law", "elementId": "resistor", "intent": "what_if", "targetLanguage": "en"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["questionId"].startswith("q_")
    assert body["source"] == "template"
    assert body["language"] == "en"
    texts = [s["text"] for s in body["suggestions"]]
    assert any("resistance" in t and "current" in t for t in texts)
    assert body["questionText"] == texts[0]
    assert 1 <= len(texts) <= 3


def test_ohms_what_if_filipino(client) -> None:
    response = client.post(
        "/api/questions",
        json={"visualizationId": "ohms-law", "elementId": "resistor", "intent": "what_if", "targetLanguage": "tl"},
    )
    body = response.json()
    texts = [s["text"] for s in body["suggestions"]]
    assert any("nangyayari" in t or "koryente" in t for t in texts)


def test_taglish_keeps_technical_terms(client) -> None:
    response = client.post(
        "/api/questions",
        json={"visualizationId": "ohms-law", "elementId": "resistor", "intent": "what_if", "targetLanguage": "taglish"},
    )
    body = response.json()
    texts = " ".join(s["text"] for s in body["suggestions"]).lower()
    assert "resistance" in texts or "koryente" in texts


def test_intent_aliases_accepted(client) -> None:
    for alias in ("clarify", "relate", "check"):
        response = client.post(
            "/api/questions",
            json={"visualizationId": "newtons-laws", "elementId": "block", "intent": alias, "targetLanguage": "en"},
        )
        assert response.status_code == 200
        assert response.json()["suggestions"]


def test_repeat_intent(client) -> None:
    response = client.post("/api/questions", json={"intent": "repeat", "targetLanguage": "en"})
    body = response.json()
    assert any("repeat" in s["text"].lower() for s in body["suggestions"])


def test_custom_question_becomes_primary(client) -> None:
    response = client.post(
        "/api/questions",
        json={
            "visualizationId": "ohms-law",
            "elementId": "battery",
            "intent": "custom",
            "targetLanguage": "en",
            "customQuestion": "Why does the battery heat up?",
        },
    )
    body = response.json()
    assert body["questionText"] == "Why does the battery heat up?"
    assert body["source"] == "template"


def test_unknown_visualization_falls_back_to_generic(client) -> None:
    response = client.post(
        "/api/questions",
        json={"visualizationId": "unknown-viz", "intent": "explain", "targetLanguage": "en", "elementLabel": "the graph"},
    )
    body = response.json()
    assert body["source"] == "template"
    assert body["suggestions"]


def test_invalid_intent_rejected(client) -> None:
    response = client.post("/api/questions", json={"intent": "bogus_intent"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_all_visualizations_support_templates(client) -> None:
    for visualization_id in ("ohms-law", "projectile-motion", "newtons-laws", "math-functions", "sorting-algorithms"):
        response = client.post(
            "/api/questions",
            json={"visualizationId": visualization_id, "intent": "what_if", "targetLanguage": "en"},
        )
        assert response.status_code == 200
        assert response.json()["suggestions"], visualization_id


def test_generation_does_not_persist_or_send(client) -> None:
    # Generation only suggests; nothing is saved or sent until the student approves via the sessions endpoint.
    response = client.post("/api/questions", json={"visualizationId": "ohms-law", "intent": "explain", "targetLanguage": "tl"})
    assert response.status_code == 200
    for session in client.get("/api/sessions").json()["sessions"]:
        detail = client.get(f"/api/sessions/{session['id']}").json()
        assert detail["questions"] == []