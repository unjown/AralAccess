import json
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import get_settings
from app.models.events import ErrorEvent, ReadyEvent, StartMessage, StopMessage

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    settings = get_settings()
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@router.websocket("/ws/transcribe")
async def ws_transcribe(websocket: WebSocket) -> None:
    """Phase 1 skeleton: accepts connections and JSON control messages.

    Binary audio frames are drained and counted. Live transcription and
    translation arrive in Phase 2; see docs/CONTRACTS.md for the protocol.
    """
    await websocket.accept()
    await websocket.send_json(ReadyEvent().model_dump(by_alias=True))
    audio_frames = 0
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            data = message.get("bytes")
            if data is not None:
                audio_frames += 1
                continue
            text = message.get("text")
            if not text:
                continue
            try:
                payload = json.loads(text)
            except json.JSONDecodeError:
                await websocket.send_json(ErrorEvent(code="invalid_json", message="Expected a JSON control message.").model_dump(by_alias=True))
                continue
            message_type = payload.get("type", "")
            if message_type == "start":
                StartMessage.model_validate(payload)
                await websocket.send_json({"type": "started", "note": "Live transcription is Phase 2; audio frames are drained."})
            elif message_type == "stop":
                StopMessage.model_validate(payload)
                await websocket.send_json({"type": "stopped", "audioFramesReceived": audio_frames})
            elif message_type == "ping":
                await websocket.send_json({"type": "pong", "timestamp": time.time()})
            else:
                await websocket.send_json(ErrorEvent(code="unknown_message_type", message=f"Unsupported message type: {message_type}").model_dump(by_alias=True))
    except WebSocketDisconnect:
        pass