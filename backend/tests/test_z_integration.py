import os
import threading
import time
import wave
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.services.transcription.engine import transcription_service

SAMPLE_WAV = Path(__file__).resolve().parents[2] / "scripts" / "samples" / "english_sample.wav"

pytestmark = pytest.mark.integration


def _read_sample_pcm() -> tuple[bytes, int]:
    with wave.open(str(SAMPLE_WAV), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        return wav_file.readframes(wav_file.getnframes()), wav_file.getframerate()


def test_live_ws_pipeline_with_real_whisper_and_argos(client) -> None:
    """Feeds the recorded English sample through the WebSocket pipeline with real models."""
    pcm, sample_rate = _read_sample_pcm()
    events: list[dict] = []
    stop_collecting = threading.Event()

    with client.websocket_connect("/ws/transcribe") as ws:
        assert ws.receive_json()["type"] == "ready"
        ws.send_json({"type": "start", "sourceLanguage": "auto", "targetLanguage": "tl", "sampleRateHz": sample_rate})
        assert ws.receive_json()["type"] == "started"

        def collect() -> None:
            while not stop_collecting.is_set():
                try:
                    events.append(ws.receive_json())
                except Exception:
                    break

        collector = threading.Thread(target=collect, daemon=True)
        collector.start()
        chunk_size = sample_rate * 2
        for offset in range(0, len(pcm), chunk_size):
            ws.send_bytes(pcm[offset : offset + chunk_size])
            time.sleep(0.4)
        time.sleep(3.0)
        ws.send_json({"type": "stop"})
        deadline = time.time() + 90
        while time.time() < deadline:
            types = {event.get("type") for event in events}
            if "stopped" in types and ("translation.final" in types or "translation.failed" in types):
                break
            time.sleep(1.0)
        time.sleep(2.0)
        stop_collecting.set()
        collector.join(timeout=3)

    finals = [event for event in events if event["type"] == "transcript.final"]
    assert finals, f"no transcript.final events; got types: {[e.get('type') for e in events]}"
    full_text = " ".join(event["originalText"] for event in finals).lower()
    assert any(word in full_text for word in ("ohm", "voltage", "current", "resistance")), full_text
    assert all(event["sourceLanguage"] == "en" for event in finals)
    assert all(event["translationStatus"] == "pending" for event in finals), "captions must not wait for translation"
    concepts = [event for event in events if event["type"] == "concept.detected"]
    assert any(event["concept"]["id"] == "ohms_law" for event in concepts)
    translations = [event for event in events if event["type"] == "translation.final"]
    failures = [event for event in events if event["type"] == "translation.failed"]
    assert translations, f"no translations completed; failures: {[e.get('message') for e in failures]}"
    assert all(event["translatedText"] for event in translations)
    assert any(event["provider"] == "argos" and event["providerType"] == "local" for event in translations)


def test_argos_real_english_to_filipino(client) -> None:
    response = client.post(
        "/api/transcribe/text",
        json={"text": "Voltage equals current times resistance.", "sourceLanguage": "en", "targetLanguage": "tl"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["translationStatus"] == "complete"
    assert body["provider"] == "argos"
    assert body["providerType"] == "local"
    assert body["translatedText"]
    assert body["translatedText"].lower() != "voltage equals current times resistance."


def test_nvidia_question_composition(client) -> None:
    if not get_settings().nvidia_api_key:
        pytest.skip("NVIDIA_API_KEY not configured")
    response = client.post(
        "/api/questions",
        json={
            "visualizationId": "ohms-law",
            "elementId": "resistor",
            "intent": "custom",
            "targetLanguage": "en",
            "keywords": ["resistance", "current"],
            "customQuestion": "What happens when resistance changes?",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["suggestions"]
    assert body["source"] in ("llm", "hybrid", "template")
    if body["source"] in ("llm", "hybrid"):
        assert body["model"]


def test_whisper_model_loads_on_demand() -> None:
    transcription_service.load()
    assert transcription_service.state == "ready"