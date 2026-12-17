from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "AralAccess"
    app_version: str = "0.1.0"
    app_protocol_version: int = 1
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_chat_model: str = "nvidia/nemotron-3.5-bolt-e4b"
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_beam_size: int = 1
    whisper_partial_window_seconds: float = 8.0
    whisper_overlap_seconds: float = 1.5
    whisper_silence_gap_seconds: float = 0.75
    whisper_min_new_audio_seconds: float = 0.4
    whisper_max_buffer_seconds: float = 300.0
    whisper_hallucination_silence_seconds: float = 2.0
    translation_provider: str = "argos"
    translation_source_lang: str = "en"
    translation_target_lang: str = "tl"
    translation_timeout_seconds: float = 15.0
    translation_cold_timeout_seconds: float = 45.0
    translation_cache_size: int = 1024
    translation_queue_size: int = 32
    translation_max_concurrency: int = 2
    llm_timeout_seconds: float = 30.0
    assistant_max_tokens: int = 700
    question_max_tokens: int = 400
    concept_llm_enabled: bool = True
    concept_llm_cooldown_seconds: float = 30.0
    context_window_segments: int = 60
    llm_context_segments: int = 12
    llm_context_max_chars: int = 4000
    max_upload_mb: int = 25
    database_path: str = str(PROJECT_ROOT / "backend" / "app" / "storage" / "aralaccess.db")
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    log_level: str = "INFO"
    warmup_on_startup: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
