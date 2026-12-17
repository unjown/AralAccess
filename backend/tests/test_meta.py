from app.core.config import Settings, get_settings


def test_settings_have_phase2_defaults() -> None:
    fields = Settings.model_fields
    assert fields["whisper_min_new_audio_seconds"].default == 0.4
    assert fields["whisper_silence_gap_seconds"].default == 0.75
    assert fields["translation_timeout_seconds"].default == 15.0
    assert fields["translation_cache_size"].default == 1024
    assert fields["translation_queue_size"].default == 32
    assert fields["context_window_segments"].default == 60
    assert fields["llm_context_segments"].default == 12
    assert fields["max_upload_mb"].default == 25
    assert fields["concept_llm_enabled"].default is True
    assert fields["database_path"].default.endswith("aralaccess.db")


def test_settings_env_override(monkeypatch) -> None:
    monkeypatch.setenv("TRANSLATION_TARGET_LANG", "en")
    monkeypatch.setenv("MAX_UPLOAD_MB", "5")
    settings = Settings()
    assert settings.translation_target_lang == "en"
    assert settings.max_upload_mb == 5


def test_health(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200


def test_ready_reports_checks(client) -> None:
    response = client.get("/ready")
    assert response.status_code in (200, 503)
    body = response.json()
    assert body["status"] in ("ready", "degraded")
    names = {check["name"] for check in body["checks"]}
    assert {"transcription", "database", "translation"} <= names
    if response.status_code == 503:
        assert body["status"] == "degraded"


def test_providers_shape(client) -> None:
    response = client.get("/providers")
    assert response.status_code == 200
    body = response.json()
    assert body["transcription"]["type"] == "local"
    assert body["transcription"]["status"] in ("ready", "loading", "unavailable")
    assert body["translation"]["type"] in ("local", "cloud")
    assert body["llm"]["type"] == "cloud"
    assert body["llm"]["status"] in ("ready", "unavailable")


def test_languages_discovery(client) -> None:
    response = client.get("/languages")
    assert response.status_code == 200
    body = response.json()
    assert "auto" in body["sources"]
    assert "en" in body["sources"]
    assert "tl" in body["sources"]
    assert len(body["sources"]) > 50
    assert "tl" in body["targets"]
    assert "en" in body["targets"]
    assert body["defaultTarget"] == "tl"
    provider_names = {p["name"] for p in body["providers"]}
    assert "argos" in provider_names
    argos = next(p for p in body["providers"] if p["name"] == "argos")
    assert argos["type"] == "local"
    pairs = {(pair["source"], pair["target"]) for pair in argos["installedPairs"]}
    assert ("en", "tl") in pairs
    assert ("tl", "en") in pairs
    assert body["note"]


def test_settings_singleton_is_cached() -> None:
    assert get_settings() is get_settings()