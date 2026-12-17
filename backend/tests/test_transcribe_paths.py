import io
import wave

import pytest

from app.core.config import get_settings
from app.services.transcription.engine import TranscriptionResult, TranscriptionSegment, transcription_service


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.setattr(get_settings(), "nvidia_api_key", "")


def _make_wav_bytes(seconds: float = 0.5, rate: int = 16000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(rate)
        wav_file.writeframes(b"\x00\x00" * int(rate * seconds))
    return buffer.getvalue()


def test_text_input_path_translates_and_detects(client, stub_provider) -> None:
    response = client.post(
        "/api/transcribe/text",
        json={"text": "The current flows through the resistor.", "sourceLanguage": "en", "targetLanguage": "tl"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "text_input"
    assert body["translationStatus"] == "complete"
    assert body["translatedText"] == "[tl] The current flows through the resistor."
    assert body["provider"] == "stub"
    assert body["providerType"] == "local"
    assert [concept["id"] for concept in body["concepts"]] == ["ohms_law"]
    assert "not live microphone" in body["note"]


def test_text_input_same_language_skips_translation(client) -> None:
    response = client.post("/api/transcribe/text", json={"text": "Hello class.", "sourceLanguage": "en", "targetLanguage": "en"})
    body = response.json()
    assert body["translationStatus"] == "skipped"
    assert body["translatedText"] is None


def test_text_input_auto_detects_source(client, stub_provider) -> None:
    response = client.post(
        "/api/transcribe/text",
        json={"text": "Ang puwersa ay katumbas ng masa times akselerasyon.", "sourceLanguage": "auto", "targetLanguage": "en"},
    )
    body = response.json()
    assert body["sourceLanguage"] == "tl"
    assert body["translationStatus"] == "complete"


def test_text_input_provider_failure_reported(client, monkeypatch) -> None:
    from tests.helpers import StubTranslationProvider

    monkeypatch.setattr("app.services.translation.manager.translation_manager._provider", StubTranslationProvider(fail=True))
    response = client.post("/api/transcribe/text", json={"text": "Hello.", "sourceLanguage": "en", "targetLanguage": "tl"})
    body = response.json()
    assert body["translationStatus"] == "failed"
    assert body["translatedText"] is None


def test_file_upload_path(client, stub_provider, monkeypatch) -> None:
    canned = TranscriptionResult(
        text="Voltage equals current times resistance.",
        language="en",
        language_probability=0.99,
        audio_duration_seconds=2.0,
        transcribe_seconds=0.1,
        model_load_seconds=0.0,
        ram_peak_mb=300.0,
        segments=[TranscriptionSegment(0.0, 2.0, "Voltage equals current times resistance.")],
    )
    monkeypatch.setattr(transcription_service, "transcribe_file", lambda path, language=None, task="transcribe": canned)
    response = client.post(
        "/api/transcribe/file",
        files={"file": ("sample.wav", _make_wav_bytes(), "audio/wav")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "file_upload"
    assert body["originalText"] == "Voltage equals current times resistance."
    assert body["sourceLanguage"] == "en"
    assert body["translatedText"] == "[tl] Voltage equals current times resistance."
    assert body["translationStatus"] == "complete"
    assert [concept["id"] for concept in body["concepts"]] == ["ohms_law"]
    assert "not live microphone" in body["note"]


def test_file_upload_size_limit(client, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    response = client.post("/api/transcribe/file", files={"file": ("big.wav", _make_wav_bytes(), "audio/wav")})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_file_upload_empty_rejected(client) -> None:
    response = client.post("/api/transcribe/file", files={"file": ("empty.wav", b"", "audio/wav")})
    assert response.status_code == 422