import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.setattr(get_settings(), "nvidia_api_key", "")


def test_validation_error_shape(client) -> None:
    response = client.post("/api/questions", json={"intent": "not_an_intent"})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["message"]
    assert isinstance(body["error"]["details"], list)


def test_not_found_shape(client) -> None:
    response = client.get("/api/sessions/lec_missing")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["error"]["message"]


def test_assistant_requires_llm_key(client) -> None:
    response = client.post("/api/assistant/chat", json={"messages": [{"role": "user", "content": "Hi"}]})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "model_unavailable"


def test_assistant_stream_requires_llm_key(client) -> None:
    response = client.post("/api/assistant/stream", json={"messages": [{"role": "user", "content": "Hi"}]})
    assert response.status_code == 503


def test_summarize_requires_llm_key(client) -> None:
    lecture_id = client.post("/api/sessions", json={}).json()["id"]
    response = client.post(f"/api/sessions/{lecture_id}/summarize")
    assert response.status_code == 503


def test_concepts_requires_input(client) -> None:
    response = client.post("/api/concepts", json={})
    assert response.status_code == 422


def test_transcribe_text_empty_rejected(client) -> None:
    response = client.post("/api/transcribe/text", json={"text": ""})
    assert response.status_code == 422


def test_transcripts_limit_clamped(client) -> None:
    response = client.get("/api/transcripts?limit=0")
    assert response.status_code == 200
    response = client.get("/api/transcripts?limit=10000")
    assert response.status_code == 200