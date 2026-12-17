import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import learning, routes, sessions, ws_transcribe
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging_config import setup_logging
from app.services.translation.provider import get_translation_provider
from app.services.transcription.engine import transcription_service
from app.storage import database

logger = logging.getLogger(__name__)


async def _warmup() -> None:
    """Load the Whisper model and warm the translation sentencizer in the background."""
    settings = get_settings()
    if settings.warmup_on_startup:
        try:
            await asyncio.to_thread(transcription_service.load)
            logger.info("Whisper model %s ready in %.1fs.", settings.whisper_model_size, transcription_service._model_load_seconds)
        except Exception:
            logger.exception("Whisper warmup failed.")
    if settings.warmup_on_startup:
        try:
            provider = get_translation_provider()
            if provider.is_available() and hasattr(provider, "warmup"):
                await asyncio.to_thread(provider.warmup)
                logger.info("Translation provider %s warmed up.", provider.name)
        except Exception:
            logger.exception("Translation warmup failed.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    database.init_db()
    warmup_task = asyncio.create_task(_warmup())
    try:
        yield
    finally:
        warmup_task.cancel()
        try:
            await warmup_task
        except (asyncio.CancelledError, Exception):
            pass


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    app.include_router(routes.router)
    app.include_router(sessions.router)
    app.include_router(learning.router)
    app.include_router(ws_transcribe.router)
    return app


app = create_app()