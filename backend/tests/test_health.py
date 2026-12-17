from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_ws_skeleton_ready_and_ping() -> None:
    client = TestClient(app)
    with client.websocket_connect("/ws/transcribe") as ws:
        first = ws.receive_json()
        assert first["type"] == "ready"
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"
        ws.send_json({"type": "start", "sourceLanguage": "auto", "targetLanguage": "tl"})
        assert ws.receive_json()["type"] == "started"