import time
from dataclasses import dataclass, field
from pathlib import Path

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


class TranscriptionService:
    """Lazy faster-whisper wrapper tuned for CPU-only operation.

    The model loads on first use and stays cached for the process lifetime.
    Whisper can only translate into English; arbitrary target languages are
    handled by the translation service, never by this engine.
    """

    def __init__(self) -> None:
        self._model = None
        self._settings = get_settings()
        self._model_load_seconds = 0.0

    def load(self):
        if self._model is None:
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
        return self._model

    def transcribe_file(self, path: str | Path, language: str | None = None, task: str = "transcribe") -> TranscriptionResult:
        import psutil

        model = self.load()
        process = psutil.Process()
        start = time.perf_counter()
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


transcription_service = TranscriptionService()