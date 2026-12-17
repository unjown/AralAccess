import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import get_settings
from app.models.events import ErrorEvent, ReadyEvent
from app.services.transcription.stream import LiveTranscriptionSession

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/transcribe")
async def ws_transcribe(websocket: WebSocket) -> None:
    await websocket.accept()
    settings = get_settings()

    async def send_json(payload) -> None:
        await websocket.send_text(json.dumps(payload))

    async def close(code: int) -> None:
        try:
            await websocket.close(code=code)
        except Exception:
            pass

    session = LiveTranscriptionSession(send_json, close)
    await session.send_event(ReadyEvent(protocol_version=settings.app_protocol_version))
    runner = asyncio.create_task(session.run())
    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            data = message.get("bytes")
            if data:
                session.handle_bytes(data)
                continue
            text = message.get("text")
            if text is not None:
                await session.handle_text(text)
                if session.state == "stopped":
                    await runner
                    break
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket transcribe loop failed.")
    finally:
        if not runner.done():
            runner.cancel()
        try:
            await runner
        except (asyncio.CancelledError, Exception):
            pass
        await session.shutdown()
        try:
            await websocket.close()
        except Exception:
            pass
