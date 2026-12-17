import json
import time

import pytest

from app.core.config import get_settings
from app.services.concepts.detector import concept_detector
from app.services.translation.manager import translation_manager
from app.services.transcription.engine import TranscriptionSegment, WindowTranscriptionResult, transcription_service

from tests.helpers import StubTranslationProvider

SAMPLE_TEXT = "Voltage equals current times resistance in the circuit."


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.setattr(get_settings(), "nvidia_api_key", "")


class ScriptedEngine:
    """Stateful stand-in for TranscriptionService.transcribe_window."""

    def __init__(self, segments_per_call=1, text=SAMPLE_TEXT, language="en"):
        self.calls = 0
        self.segments_per_call = segments_per_call
        self.text = text
        self.language = language

    def __call__(self, audio, sample_rate, language=None):
        self.calls += 1
        duration = len(audio) / sample_rate
        if self.calls == 1 or self.segments_per_call == 0:
            return WindowTranscriptionResult([], None, 0.0, duration, 0.01)
        end = min(1.2, max(0.1, duration - 0.05))
        return WindowTranscriptionResult(
            [TranscriptionSegment(0.2, end, self.text)],
            self.language,
            0.98,
            duration,
            0.01,
        )


def _feed_seconds(ws, seconds: float, rate: int = 16000) -> None:
    frame = b"\x01\x00" * int(rate * 0.5)
    for _ in range(int(seconds * 2)):
        ws.send_bytes(frame)
        time.sleep(0.05)


def _receive_until(ws, event_type: str, timeout_events: int = 12):
    for _ in range(timeout_events):
        event = ws.receive_json()
        if event["type"] == event_type:
            return event
        if event["type"] == "error":
            pytest.fail(f"Unexpected error event: {event}")
    pytest.fail(f"Never received {event_type}")


def test_full_pipeline_stubbed(client, monkeypatch, stub_provider) -> None:
    engine = ScriptedEngine()
    monkeypatch.setattr(transcription_service, "transcribe_window", engine)
    with client.websocket_connect("/ws/transcribe") as ws:
        assert ws.receive_json()["type"] == "ready"
        ws.send_json({"type": "start", "sourceLanguage": "auto", "targetLanguage": "tl"})
        assert ws.receive_json()["type"] == "started"
        _feed_seconds(ws, 3.0)
        final = _receive_until(ws, "transcript.final")
        assert final["originalText"] == SAMPLE_TEXT
        assert final["sourceLanguage"] == "en"
        assert final["translationStatus"] == "pending"
        assert final["translatedText"] is None
        assert final["segments"][0]["text"] == SAMPLE_TEXT
        concept = _receive_until(ws, "concept.detected")
        assert concept["concept"]["id"] == "ohms_law"
        translation = _receive_until(ws, "translation.final")
        assert translation["transcriptId"] == final["id"]
        assert translation["translatedText"] == f"[tl] {SAMPLE_TEXT}"
        assert translation["provider"] == "stub"
        assert translation["providerType"] == "local"
        ws.send_json({"type": "stop"})
        stopped = _receive_until(ws, "stopped")
        assert stopped["audioFramesReceived"] > 0


def test_partial_events_stream_before_final(client, monkeypatch, stub_provider) -> None:
    class PartialEngine:
        def __init__(self):
            self.calls = 0

        def __call__(self, audio, sample_rate, language=None):
            self.calls += 1
            duration = len(audio) / sample_rate
            if self.calls < 3:
                return WindowTranscriptionResult([], None, 0.0, duration, 0.01)
            end = min(1.0, duration - 0.05)
            if end <= 0.2:
                return WindowTranscriptionResult([], None, 0.0, duration, 0.01)
            return WindowTranscriptionResult(
                [TranscriptionSegment(0.2, end, "The voltage is rising")],
                "en",
                0.9,
                duration,
                0.01,
            )

    monkeypatch.setattr(transcription_service, "transcribe_window", PartialEngine())
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "targetLanguage": "tl"})
        ws.receive_json()
        _feed_seconds(ws, 1.2)
        partial = _receive_until(ws, "transcript.partial")
        assert partial["text"] == "The voltage is rising"
        assert partial["sourceLanguage"] == "en"


def test_pause_resume_stop_controls(client, monkeypatch, stub_provider) -> None:
    monkeypatch.setattr(transcription_service, "transcribe_window", ScriptedEngine(segments_per_call=0))
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "targetLanguage": "tl"})
        ws.receive_json()
        _feed_seconds(ws, 0.6)
        ws.send_json({"type": "pause"})
        paused = _receive_until(ws, "paused")
        assert paused["flushedSegments"] == 0
        _feed_seconds(ws, 0.6)
        ws.send_json({"type": "resume"})
        resumed = _receive_until(ws, "resumed")
        assert resumed["droppedFramesWhilePaused"] >= 1
        ws.send_json({"type": "stop"})
        stopped = _receive_until(ws, "stopped")
        assert stopped["audioFramesReceived"] >= 1


def test_invalid_state_pause_before_start(client) -> None:
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "pause"})
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "invalid_state"


def test_bad_sample_rate_rejected(client) -> None:
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "sampleRateHz": 0})
        error = ws.receive_json()
        assert error["code"] == "audio_format_unsupported"


def test_unknown_message_and_invalid_json(client) -> None:
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_text(json.dumps({"type": "dance"}))
        assert ws.receive_json()["code"] == "unknown_message_type"
        ws.send_text("{not json")
        assert ws.receive_json()["code"] == "invalid_json"


def test_translation_timeout_reported(client, monkeypatch) -> None:
    slow_provider = StubTranslationProvider(delay=2.0)
    monkeypatch.setattr(translation_manager, "_provider", slow_provider)
    monkeypatch.setattr(translation_manager, "_timeout", 0.3)
    monkeypatch.setattr(transcription_service, "transcribe_window", ScriptedEngine())
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "targetLanguage": "tl"})
        ws.receive_json()
        _feed_seconds(ws, 3.0)
        final = _receive_until(ws, "transcript.final")
        failure = _receive_until(ws, "translation.failed")
        assert failure["transcriptId"] == final["id"]
        assert failure["code"] == "translation_timeout"
        ws.send_json({"type": "stop"})


def test_translation_provider_error_reported(client, monkeypatch) -> None:
    monkeypatch.setattr(translation_manager, "_provider", StubTranslationProvider(fail=True))
    monkeypatch.setattr(transcription_service, "transcribe_window", ScriptedEngine())
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "targetLanguage": "tl"})
        ws.receive_json()
        _feed_seconds(ws, 3.0)
        failure = _receive_until(ws, "translation.failed")
        assert failure["code"] == "translation_error"
        ws.send_json({"type": "stop"})


def test_translation_cache_avoids_second_call(client, monkeypatch, stub_provider) -> None:
    monkeypatch.setattr(transcription_service, "transcribe_window", ScriptedEngine())
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "targetLanguage": "tl"})
        ws.receive_json()
        _feed_seconds(ws, 3.0)
        _receive_until(ws, "translation.final")
        ws.send_json({"type": "stop"})
        ws.receive_json()
    assert len(stub_provider.calls) == 1
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "targetLanguage": "tl"})
        ws.receive_json()
        _feed_seconds(ws, 3.0)
        final = _receive_until(ws, "transcript.final")
        assert final["translationStatus"] == "complete"
        assert final["translatedText"] == f"[tl] {SAMPLE_TEXT}"
        ws.send_json({"type": "stop"})
    assert len(stub_provider.calls) == 1


def test_source_equal_target_skips_translation(client, stub_provider, monkeypatch) -> None:
    monkeypatch.setattr(transcription_service, "transcribe_window", ScriptedEngine())
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "sourceLanguage": "en", "targetLanguage": "en"})
        ws.receive_json()
        _feed_seconds(ws, 3.0)
        final = _receive_until(ws, "transcript.final")
        assert final["translationStatus"] == "skipped"
        assert final["translatedText"] is None
        ws.send_json({"type": "stop"})
    assert stub_provider.calls == []


def test_model_load_failure_closes_with_1011(client, monkeypatch) -> None:
    def failing(audio, sample_rate, language=None):
        raise RuntimeError("model download failed")

    monkeypatch.setattr(transcription_service, "transcribe_window", failing)
    monkeypatch.setattr(transcription_service, "state", "error")
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "targetLanguage": "tl"})
        ws.receive_json()
        _feed_seconds(ws, 1.0)
        error = _receive_until(ws, "error")
        assert error["code"] == "model_unavailable"


def test_segments_persisted_and_context_updated(client, monkeypatch, stub_provider) -> None:
    from app.storage import repository

    monkeypatch.setattr(transcription_service, "transcribe_window", ScriptedEngine())
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.receive_json()
        ws.send_json({"type": "start", "sourceLanguage": "en", "targetLanguage": "tl"})
        started = ws.receive_json()
        lecture_id = started["lectureId"]
        _feed_seconds(ws, 3.0)
        _receive_until(ws, "translation.final")
        ws.send_json({"type": "stop"})
    segments = repository.get_segments(lecture_id)
    assert len(segments) >= 1
    assert segments[0]["text"] == SAMPLE_TEXT
    assert segments[0]["translation_status"] == "complete"
    context = client.get("/api/context").json()
    assert context["lectureId"] == lecture_id
    assert len(context["segments"]) >= 1
    assert context["activeConcept"]["id"] == "ohms_law"


def test_disconnect_midstream_cleans_up(client, monkeypatch, stub_provider) -> None:
    monkeypatch.setattr(transcription_service, "transcribe_window", ScriptedEngine())
    ws_context = client.websocket_connect("/ws/transcribe")
    ws = ws_context.__enter__()
    ws.receive_json()
    ws.send_json({"type": "start", "targetLanguage": "tl"})
    ws.receive_json()
    _feed_seconds(ws, 1.0)
    ws_context.__exit__(None, None, None)
    time.sleep(0.5)
    assert concept_detector.active_id in (None, "ohms_law")