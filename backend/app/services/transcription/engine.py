import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np

from app.core.config import PROJECT_ROOT, get_settings


def _peak_rss_mb(process) -> float:
    info = process.memory_full_info()
    peak = getattr(info, "peak_wset", None) or info.rss
    return peak / 1e6


@dataclass
class TranscriptionSegment:
    start: float
    end: float
    text: str


@dataclass
class TranscriptionResult:
    text: str
    language: str
    language_probability: float
    audio_duration_seconds: float
    transcribe_seconds: float
    model_load_seconds: float
    ram_peak_mb: float
    segments: list[TranscriptionSegment] = field(default_factory=list)


@dataclass
class WindowTranscriptionResult:
    segments: list[TranscriptionSegment]
    detected_language: Optional[str]
    language_probability: float
    duration_seconds: float
    transcribe_seconds: float


class TranscriptionService:
    """Lazy faster-whisper wrapper tuned for CPU-only operation.

    The model loads on first use and stays cached for the process lifetime.
    Whisper can only translate into English; arbitrary target languages are
    handled by the translation service, never by this engine.

    All model calls are serialized with a threading lock because the
    underlying ctranslate2 model is not thread-safe and REST uploads can run
    concurrently with WebSocket sessions.
    """

    def __init__(self) -> None:
        self._model = None
        self._settings = get_settings()
        self._model_load_seconds = 0.0
        self._load_lock = threading.Lock()
        self._transcribe_lock = threading.Lock()
        self.state = "unloaded"
        self.load_error: Optional[str] = None

    def load(self):
        with self._load_lock:
            if self._model is None:
                self.state = "loading"
                try:
                    from faster_whisper import WhisperModel

                    start = time.perf_counter()
                    model_root = PROJECT_ROOT / "models"
                    model_root.mkdir(parents=True, exist_ok=True)
                    self._model = WhisperModel(
                        self._settings.whisper_model_size,
                        device=self._settings.whisper_device,
                        compute_type=self._settings.whisper_compute_type,
                        download_root=str(model_root),
                    )
                    self._model_load_seconds = time.perf_counter() - start
                    self.state = "ready"
                except Exception as exc:
                    self.state = "error"
                    self.load_error = str(exc)
                    raise
            return self._model

    def _transcribe_kwargs(self, language: Optional[str]) -> dict:
        kwargs = {
            "language": language,
            "task": "transcribe",
            "beam_size": self._settings.whisper_beam_size,
            "condition_on_previous_text": False,
            "vad_filter": True,
            "hallucination_silence_threshold": self._settings.whisper_hallucination_silence_seconds,
            "initial_prompt": "Classroom science terms: Ohm's law, voltage, current, resistance, Newton's laws, projectile motion, quadratic function, bubble sort.",
        }
        if language is None:
            kwargs["language_detection_segments"] = 1
        return kwargs

    def transcribe_file(self, path: str | Path, language: str | None = None, task: str = "transcribe") -> TranscriptionResult:
        import psutil

        model = self.load()
        process = psutil.Process()
        start = time.perf_counter()
        with self._transcribe_lock:
            segments, info = model.transcribe(str(path), language=language, task=task, vad_filter=True)
            segment_list = [TranscriptionSegment(s.start, s.end, s.text.strip()) for s in segments]
        transcribe_seconds = time.perf_counter() - start
        return TranscriptionResult(
            text=" ".join(s.text for s in segment_list).strip(),
            language=info.language,
            language_probability=info.language_probability,
            audio_duration_seconds=info.duration,
            transcribe_seconds=transcribe_seconds,
            model_load_seconds=self._model_load_seconds,
            ram_peak_mb=_peak_rss_mb(process),
            segments=segment_list,
        )

    def transcribe_window(self, audio: np.ndarray, sample_rate: int, language: Optional[str] = None) -> WindowTranscriptionResult:
        """Transcribe a float32 mono window. sample_rate must be 16000 (caller resamples)."""
        model = self.load()
        start = time.perf_counter()
        with self._transcribe_lock:
            segments, info = model.transcribe(audio, **self._transcribe_kwargs(language))
            segment_list = [TranscriptionSegment(s.start, s.end, s.text.strip()) for s in segments]
        return WindowTranscriptionResult(
            segments=segment_list,
            detected_language=info.language,
            language_probability=info.language_probability,
            duration_seconds=len(audio) / sample_rate,
            transcribe_seconds=time.perf_counter() - start,
        )


transcription_service = TranscriptionService()
