from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.models.schemas import (
    CheckResult,
    HealthResponse,
    LanguagesResponse,
    LanguageProviderInfo,
    ProviderStatus,
    ProvidersResponse,
    ReadyResponse,
)
from app.services.language.detection import get_whisper_language_codes
from app.services.translation.manager import translation_manager
from app.services.translation.provider import get_translation_providers
from app.services.transcription.engine import transcription_service
from app.storage import database

router = APIRouter(tags=["meta"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(status="ok", service=settings.app_name, version=settings.app_version)


@router.get("/ready")
async def ready() -> JSONResponse:
    checks: list[CheckResult] = []
    transcription_state = transcription_service.state
    if transcription_state == "ready":
        checks.append(CheckResult(name="transcription", status="ok", detail=f"whisper {get_settings().whisper_model_size} loaded"))
    elif transcription_state in ("unloaded", "loading"):
        checks.append(CheckResult(name="transcription", status="degraded", detail=f"model {transcription_state}"))
    else:
        checks.append(CheckResult(name="transcription", status="error", detail=transcription_service.load_error))
    try:
        database.check_db_writable()
        checks.append(CheckResult(name="database", status="ok"))
    except Exception as exc:
        checks.append(CheckResult(name="database", status="error", detail=str(exc)))
    provider = translation_manager.provider
    if provider.is_available() and get_settings().warmup_on_startup and not getattr(provider, "is_warm", True):
        checks.append(CheckResult(name="translation", status="degraded", detail=f"{provider.name} warming up"))
    elif provider.is_available():
        checks.append(CheckResult(name="translation", status="ok", detail=provider.name))
    else:
        checks.append(CheckResult(name="translation", status="degraded", detail=f"{provider.name} unavailable"))
    degraded = any(check.status != "ok" for check in checks)
    payload = ReadyResponse(status="degraded" if degraded else "ready", checks=checks).model_dump(by_alias=True, mode="json")
    return JSONResponse(status_code=503 if degraded else 200, content=payload)


@router.get("/providers", response_model=ProvidersResponse)
async def providers() -> ProvidersResponse:
    settings = get_settings()
    state = transcription_service.state
    transcription_status = "ready" if state == "ready" else ("unavailable" if state == "error" else "loading")
    transcription = ProviderStatus(
        name="faster-whisper",
        type="local",
        status=transcription_status,
        detail=transcription_service.load_error if state == "error" else f"model={settings.whisper_model_size} device={settings.whisper_device} compute={settings.whisper_compute_type}",
        model=settings.whisper_model_size,
    )
    translation_provider = translation_manager.provider
    translation = ProviderStatus(
        name=translation_provider.name,
        type=translation_provider.provider_type,
        status="loading" if translation_provider.is_available() and settings.warmup_on_startup and not getattr(translation_provider, "is_warm", True) else ("ready" if translation_provider.is_available() else "unavailable"),
        detail=translation_provider.note(),
    )
    llm = ProviderStatus(
        name="nvidia",
        type="cloud",
        status="ready" if settings.nvidia_api_key else "unavailable",
        detail="NVIDIA_API_KEY configured" if settings.nvidia_api_key else "NVIDIA_API_KEY not set; LLM features disabled",
        model=settings.nvidia_chat_model if settings.nvidia_api_key else None,
    )
    return ProvidersResponse(transcription=transcription, translation=translation, llm=llm)


@router.get("/languages", response_model=LanguagesResponse)
async def languages() -> LanguagesResponse:
    settings = get_settings()
    providers_list = []
    for provider in get_translation_providers():
        providers_list.append(
            LanguageProviderInfo(
                name=provider.name,
                type=provider.provider_type,
                available=provider.is_available(),
                installed_pairs=provider.installed_pairs(),
                note=provider.note(),
            )
        )
    active = translation_manager.provider
    targets: list[str] = []
    note = None
    if active.name == "argos":
        seen = set()
        for pair in active.installed_pairs():
            if pair["target"] not in seen:
                seen.add(pair["target"])
                targets.append(pair["target"])
        note = "Targets are the installed Argos language packages. 'fil' is accepted as an alias of 'tl'."
    else:
        targets = ["en", "tl", "fil"]
        note = "Cloud LLM targets. English and Filipino are verified; other pairs are unverified."
    sources = ["auto", *get_whisper_language_codes()]
    return LanguagesResponse(
        sources=sources,
        targets=targets,
        default_source="auto",
        default_target=settings.translation_target_lang,
        provider=active.name,
        providers=providers_list,
        note=note,
    )
