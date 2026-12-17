from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "AralAccess"


def test_app_startup_runs_lifespan() -> None:
    with TestClient(app) as startup_client:
        response = startup_client.get("/health")
        assert response.status_code == 200


def test_ws_ready_ping_and_start(client) -> None:
    with client.websocket_connect("/ws/transcribe") as ws:
        first = ws.receive_json()
        assert first["type"] == "ready"
        assert first["protocolVersion"] == 1
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"
        ws.send_json({"type": "start", "sourceLanguage": "auto", "targetLanguage": "tl"})
        started = ws.receive_json()
        assert started["type"] == "started"
        assert started["lectureId"].startswith("lec_")