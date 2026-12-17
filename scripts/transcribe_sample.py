"""Transcribe an audio file with faster-whisper; report latency and RAM per the download policy.

Usage: backend\\.venv\\Scripts\\python.exe scripts\\transcribe_sample.py <audio-file> [language] [model-size]
Examples:
    scripts\\transcribe_sample.py scripts\\samples\\english_sample.wav en tiny
    scripts\\transcribe_sample.py scripts\\samples\\filipino_sample.mp3 tl base
"""
import sys
import time
from pathlib import Path

import psutil

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    audio_path = Path(sys.argv[1])
    if not audio_path.exists():
        raise SystemExit(f"Audio file not found: {audio_path}")
    language = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "auto" else None
    model_size = sys.argv[3] if len(sys.argv) > 3 else get_settings().whisper_model_size

    from faster_whisper import WhisperModel

    process = psutil.Process()
    ram_baseline_mb = process.memory_info().rss / 1e6
    load_start = time.perf_counter()
    model = WhisperModel(model_size, device="cpu", compute_type="int8", download_root=str(PROJECT_ROOT / "models"))
    load_seconds = time.perf_counter() - load_start
    loaded_mb = process.memory_info().rss / 1e6

    stt_start = time.perf_counter()
    segments, info = model.transcribe(str(audio_path), language=language, vad_filter=True)
    segment_list = list(segments)
    stt_seconds = time.perf_counter() - stt_start
    info_peak = process.memory_full_info()
    ram_peak_mb = (getattr(info_peak, "peak_wset", None) or info_peak.rss) / 1e6

    print(f"file={audio_path.name} model={model_size} language={info.language} (p={info.language_probability:.2f}) audio_duration={info.duration:.2f}s")
    print(f"model_load_seconds={load_seconds:.2f} transcribe_seconds={stt_seconds:.2f} realtime_factor={stt_seconds / max(info.duration, 0.01):.2f}")
    print(f"ram_baseline_mb={ram_baseline_mb:.0f} ram_after_load_mb={loaded_mb:.0f} ram_peak_mb={ram_peak_mb:.0f}")
    print("segments:")
    for segment in segment_list:
        print(f"  [{segment.start:6.2f} -> {segment.end:6.2f}] {segment.text.strip()}")


if __name__ == "__main__":
    main()