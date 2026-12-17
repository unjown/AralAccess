import asyncio
import json
import logging
from collections import deque
from typing import Any, Awaitable, Callable, Optional
from uuid import uuid4

import numpy as np

from app.core.config import get_settings
from app.core.languages import normalize_language_code
from app.models.events import (
    ConceptDetectedEvent,
    ErrorEvent,
    PausedEvent,
    PongEvent,
    ResumedEvent,
    StartMessage,
    StartedEvent,
    StoppedEvent,
    TranscriptFinalEvent,
    TranscriptPartialEvent,
    TranscriptSegment,
    TranslationFailedEvent,
    TranslationFinalEvent,
    utc_now_iso,
)
from app.services.concepts.detector import concept_detector, detect_for_text
from app.services.context.store import ContextSegment, context_store
from app.services.language.detection import detect_language
from app.services.translation.manager import translation_manager
from app.services.transcription.engine import transcription_service
from app.services.transcription.science_refinement import refine_scientific_caption
from app.storage import repository

logger = logging.getLogger(__name__)

TICK_SECONDS = 0.25
FINAL_TOLERANCE_SECONDS = 0.15
MIN_WINDOW_SECONDS = 0.15
SAMPLE_RATE = 16000


class SessionFatalError(Exception):
    pass


class LiveTranscriptionSession:
    """One WebSocket connection: PCM16 audio in, caption events out.

    Pipeline: audio buffer -> windowed Whisper transcription -> finalized
    segments (original captions immediately) -> async translation worker ->
    concept detection on finalized text. Translation never blocks captions.
    """

    def __init__(self, send_json: Callable[[Any], Awaitable[None]], close: Callable[[int], Awaitable[None]]):
        self._settings = get_settings()
        self._send_json = send_json
        self._close = close
        self.audio = bytearray()
        self._carry_byte: Optional[int] = None
        self.state = "created"
        self.source_language = "auto"
        self.target_language = "tl"
        self.sample_rate = SAMPLE_RATE
        self.watermark = 0.0
        self.audio_frames_received = 0
        self.dropped_frames_while_paused = 0
        self.lecture_id: Optional[str] = None
        self._last_partial_text: Optional[str] = None
        self._recent_final_texts: deque[str] = deque(maxlen=2)
        self._last_concept_confidence = 0.0
        self._last_concept_id: Optional[str] = None
        self._shutting_down = False
        self._send_failed = False
        self._worker_busy = False
        self._translation_queue: asyncio.Queue = asyncio.Queue(maxsize=self._settings.translation_queue_size)
        self._worker_task: Optional[asyncio.Task] = None
        self._flushed_segments = 0

    @property
    def is_active(self) -> bool:
        return self.state in ("streaming", "paused")

    def buffered_seconds(self) -> float:
        return len(self.audio) / (self.sample_rate * 2)

    async def send_event(self, event) -> None:
        try:
            await self._send_json(event.model_dump(by_alias=True, mode="json"))
        except Exception:
            self._shutting_down = True
            self._send_failed = True

    async def handle_text(self, raw: str) -> None:
        try:
            message = json.loads(raw)
        except (ValueError, TypeError):
            await self.send_event(ErrorEvent(code="invalid_json", message="Message is not valid JSON."))
            return
        if not isinstance(message, dict):
            await self.send_event(ErrorEvent(code="invalid_json", message="Message must be a JSON object."))
            return
        message_type = message.get("type")
        if message_type == "start":
            await self._handle_start(message)
        elif message_type == "pause":
            await self._handle_pause()
        elif message_type == "resume":
            await self._handle_resume()
        elif message_type == "stop":
            await self._handle_stop()
        elif message_type == "ping":
            await self.send_event(PongEvent())
        else:
            await self.send_event(ErrorEvent(code="unknown_message_type", message=f"Unknown message type '{message_type}'."))

    async def _handle_start(self, message: dict) -> None:
        if self.state != "created":
            await self.send_event(ErrorEvent(code="invalid_state", message=f"Cannot start from state '{self.state}'."))
            return
        try:
            start = StartMessage.model_validate(message)
        except Exception as exc:
            await self.send_event(ErrorEvent(code="audio_format_unsupported", message=f"Invalid start message: {exc}"))
            return
        self.source_language = start.source_language
        self.target_language = normalize_language_code(start.target_language) or "tl"
        if not isinstance(start.sample_rate_hz, int) or start.sample_rate_hz <= 0:
            await self.send_event(ErrorEvent(code="audio_format_unsupported", message="sampleRateHz must be a positive integer."))
            return
        self.sample_rate = start.sample_rate_hz
        subject = start.subject
        requested_lecture = start.lecture_id
        if requested_lecture and repository.get_lecture(requested_lecture):
            self.lecture_id = requested_lecture
            context_store.attach_existing(requested_lecture)
        else:
            self.lecture_id = repository.generate_lecture_id()
            repository.create_lecture(self.lecture_id, self.source_language, self.target_language, subject)
            context_store.start_lecture(self.lecture_id, self.source_language, self.target_language, subject)
        concept_detector.reset()
        self.state = "streaming"
        self._worker_task = asyncio.create_task(self._translation_worker())
        await self.send_event(StartedEvent(lecture_id=self.lecture_id, note="Transcription started. Send binary PCM16 mono audio frames."))

    async def _handle_pause(self) -> None:
        if self.state != "streaming":
            await self.send_event(ErrorEvent(code="invalid_state", message=f"Cannot pause from state '{self.state}'."))
            return
        flushed = await self._transcribe_tick(flush=True)
        self._flushed_segments += flushed
        self.state = "paused"
        await self.send_event(PausedEvent(flushed_segments=flushed))

    async def _handle_resume(self) -> None:
        if self.state != "paused":
            await self.send_event(ErrorEvent(code="invalid_state", message=f"Cannot resume from state '{self.state}'."))
            return
        dropped = self.dropped_frames_while_paused
        self.dropped_frames_while_paused = 0
        self.state = "streaming"
        await self.send_event(ResumedEvent(dropped_frames_while_paused=dropped))

    async def _handle_stop(self) -> None:
        if self.state in ("stopped", "created"):
            await self.send_event(StoppedEvent(audio_frames_received=self.audio_frames_received, flushed_segments=self._flushed_segments))
            return
        flushed = await self._transcribe_tick(flush=True)
        self._flushed_segments += flushed
        self.state = "stopped"
        await self.send_event(StoppedEvent(audio_frames_received=self.audio_frames_received, flushed_segments=self._flushed_segments))

    def handle_bytes(self, data: bytes) -> None:
        if self.state == "paused":
            self.dropped_frames_while_paused += 1
            return
        if self.state != "streaming":
            return
        self.audio_frames_received += 1
        if self._carry_byte is not None:
            data = bytes([self._carry_byte]) + data
            self._carry_byte = None
        if len(data) % 2 == 1:
            self._carry_byte = data[-1]
            data = data[:-1]
        self.audio.extend(data)
        self._trim_buffer()

    def _trim_buffer(self) -> None:
        max_bytes = int(self._settings.whisper_max_buffer_seconds * self.sample_rate * 2)
        if len(self.audio) <= max_bytes:
            return
        drop = len(self.audio) - max_bytes
        if drop % 2:
            drop += 1
        del self.audio[:drop]
        dropped_seconds = drop / (self.sample_rate * 2)
        self.watermark = max(0.0, self.watermark - dropped_seconds)
        logger.warning("Trimmed %.1fs of buffered audio (backlog exceeded max buffer).", dropped_seconds)

    def _decode_window(self, start_seconds: float, end_seconds: float) -> np.ndarray:
        bytes_per_second = self.sample_rate * 2
        start_byte = max(0, int(start_seconds * bytes_per_second))
        end_byte = min(len(self.audio), int(end_seconds * bytes_per_second))
        if start_byte % 2:
            start_byte += 1
        if end_byte % 2:
            end_byte -= 1
        if end_byte - start_byte < 2:
            return np.zeros(0, dtype=np.float32)
        chunk = bytes(self.audio[start_byte:end_byte])
        samples = np.frombuffer(chunk, dtype="<i2").astype(np.float32) / 32768.0
        return _resample_to_16k(samples, self.sample_rate)

    async def run(self) -> None:
        """Main transcription loop. Runs until stop, disconnect or fatal error."""
        try:
            while not self._shutting_down and self.state != "stopped":
                await asyncio.sleep(TICK_SECONDS)
                if self.state != "streaming":
                    continue
                new_audio = self.buffered_seconds() - self.watermark
                if new_audio < self._settings.whisper_min_new_audio_seconds:
                    continue
                await self._transcribe_tick()
        except SessionFatalError:
            self.state = "error"
            await self._close(1011)
        finally:
            await self._shutdown_worker()

    async def _transcribe_tick(self, flush: bool = False) -> int:
        window_start = max(0.0, self.watermark - self._settings.whisper_overlap_seconds)
        window_end = self.buffered_seconds()
        if window_end - window_start < MIN_WINDOW_SECONDS:
            return 0
        audio = self._decode_window(window_start, window_end)
        if len(audio) < int(MIN_WINDOW_SECONDS * SAMPLE_RATE):
            return 0
        language = None if self.source_language == "auto" else (normalize_language_code(self.source_language) or self.source_language)
        try:
            result = await asyncio.to_thread(transcription_service.transcribe_window, audio, SAMPLE_RATE, language)
        except Exception as exc:
            if transcription_service.state == "error":
                await self.send_event(ErrorEvent(code="model_unavailable", message=f"Whisper model failed to load: {exc}"))
                raise SessionFatalError(str(exc))
            await self.send_event(ErrorEvent(code="internal_error", message=f"Transcription tick failed: {exc}"))
            return 0
        silence_gap = 0.0 if flush else self._settings.whisper_silence_gap_seconds
        finalize_cutoff = window_end - silence_gap
        new_finals: list[tuple[float, float, str]] = []
        partial_segments: list[tuple[float, float, str]] = []
        for segment in result.segments:
            abs_start = window_start + segment.start
            abs_end = window_start + segment.end
            if abs_end <= self.watermark + FINAL_TOLERANCE_SECONDS:
                continue
            if abs_end <= finalize_cutoff:
                new_finals.append((abs_start, abs_end, segment.text))
            elif not flush:
                partial_segments.append((abs_start, abs_end, segment.text))
        emitted = 0
        for abs_start, abs_end, text in new_finals:
            text = text.strip()
            if not text:
                continue
            await self._emit_final(abs_start, abs_end, text, result.detected_language)
            emitted += 1
            self._flushed_segments += 1
        if new_finals:
            self.watermark = max(self.watermark, max(end for _, end, _ in new_finals))
        if partial_segments:
            partial_text = " ".join(text for _, _, text in partial_segments).strip()
            if partial_text and partial_text != self._last_partial_text:
                self._last_partial_text = partial_text
                first_start = min(start for start, _, _ in partial_segments)
                last_end = max(end for _, end, _ in partial_segments)
                await self.send_event(
                    TranscriptPartialEvent(
                        text=partial_text,
                        source_language=result.detected_language or self.source_language,
                        start=first_start,
                        end=last_end,
                    )
                )
        elif flush:
            self._last_partial_text = None
        return emitted

    async def _emit_final(self, start: float, end: float, text: str, detected_language: Optional[str]) -> None:
        refined_text = refine_scientific_caption(text, list(self._recent_final_texts))
        self._recent_final_texts.append(refined_text)
        caption_text = refined_text
        source = detected_language or detect_language(caption_text) or "auto"
        target = self.target_language
        segment_id = uuid4().hex
        translated: Optional[str] = None
        status = "pending"
        if source == target or source == "auto":
            status = "skipped"
            if source == "auto":
                logger.info("Source language unresolved for segment %s; translation skipped.", segment_id)
        else:
            cached = translation_manager.cached(caption_text, source, target)
            if cached is not None:
                translated = cached
                status = "complete"
        event = TranscriptFinalEvent(
            id=segment_id,
            original_text=text,
            refined_text=refined_text if refined_text != text else None,
            translated_text=translated,
            translation_status=status,
            source_language=source,
            target_language=target,
            segments=[TranscriptSegment(start=start, end=end, text=text)],
            created_at=utc_now_iso(),
        )
        await self.send_event(event)
        if self.lecture_id:
            repository.insert_segment(segment_id, self.lecture_id, start, end, text, source, target, translated, status, refined_text if refined_text != text else None)
            context_store.add_segment(
                ContextSegment(
                    id=segment_id,
                    start=start,
                    end=end,
                    text=caption_text,
                    translated_text=translated,
                    source_language=source,
                    target_language=target,
                    translation_status=status,
                    created_at=utc_now_iso(),
                )
            )
        outcome = await asyncio.to_thread(detect_for_text, caption_text)
        confidence_crossed = outcome.active and outcome.active.id == self._last_concept_id and self._last_concept_confidence < 0.65 <= outcome.active.confidence
        if outcome.active and (outcome.changed or confidence_crossed):
            matched_keywords = outcome.matches[0].matched_keywords if outcome.matches else []
            context_store.record_concept(outcome.active, matched_keywords)
            if self.lecture_id:
                repository.insert_concept(self.lecture_id, outcome.active.id, outcome.active.confidence, matched_keywords)
            await self.send_event(ConceptDetectedEvent(concept=outcome.active))
            self._last_concept_id = outcome.active.id
            self._last_concept_confidence = outcome.active.confidence
        if status == "pending":
            self._enqueue_translation(segment_id, caption_text, source, target)

    def _enqueue_translation(self, segment_id: str, text: str, source: str, target: str) -> None:
        try:
            self._translation_queue.put_nowait((segment_id, text, source, target))
        except asyncio.QueueFull:
            asyncio.create_task(
                self.send_event(
                    TranslationFailedEvent(
                        transcript_id=segment_id,
                        code="translation_overloaded",
                        message="Translation queue is full; caption shown without translation.",
                        provider=translation_manager.provider.name,
                    )
                )
            )

    async def _translation_worker(self) -> None:
        while True:
            if self._send_failed:
                break
            try:
                item = await asyncio.wait_for(self._translation_queue.get(), timeout=0.5)
            except asyncio.TimeoutError:
                if self._shutting_down and self._translation_queue.empty():
                    break
                continue
            segment_id, text, source, target = item
            self._worker_busy = True
            try:
                outcome = await translation_manager.translate(text, source, target)
            finally:
                self._worker_busy = False
            if outcome.status == "complete" and outcome.text:
                if self.lecture_id:
                    repository.update_segment_translation(segment_id, outcome.text, target)
                    context_store.update_segment_translation(segment_id, outcome.text)
                await self.send_event(
                    TranslationFinalEvent(
                        transcript_id=segment_id,
                        translated_text=outcome.text,
                        provider=outcome.provider or "",
                        provider_type=outcome.provider_type or "local",
                        latency_ms=outcome.latency_ms,
                    )
                )
            else:
                if self.lecture_id:
                    repository.mark_segment_translation_failed(segment_id)
                await self.send_event(
                    TranslationFailedEvent(
                        transcript_id=segment_id,
                        code=outcome.code or "translation_error",
                        message=outcome.message or "Translation failed.",
                        provider=outcome.provider,
                    )
                )

    async def _shutdown_worker(self) -> None:
        """Let queued translations finish (bounded), then stop the worker.

        A cold Argos start can take ~13 s for the first call, so the drain
        budget is generous; captions are never blocked by this wait because
        the worker only runs after transcript.final events were sent.
        """
        self._shutting_down = True
        if self._worker_task is None or self._worker_task.done():
            return
        if self._translation_queue.empty() and not self._worker_busy:
            # The worker exits on its own within one poll cycle; never block
            # shutdown on an idle worker (avoids cancellation races on disconnect).
            return
        drain_timeout = max(self._settings.translation_timeout_seconds, self._settings.translation_cold_timeout_seconds) * 2
        try:
            await asyncio.wait_for(self._worker_task, timeout=drain_timeout)
        except asyncio.TimeoutError:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except BaseException:
                pass
        except asyncio.CancelledError:
            self._worker_task.cancel()
            raise
        except Exception:
            pass

    async def shutdown(self) -> None:
        if self.state not in ("stopped", "error"):
            self.state = "stopped"
        await self._shutdown_worker()


def _resample_to_16k(samples: np.ndarray, source_rate: int) -> np.ndarray:
    if source_rate == SAMPLE_RATE or len(samples) == 0:
        return samples.astype(np.float32)
    target_length = int(round(len(samples) * SAMPLE_RATE / source_rate))
    if target_length <= 0:
        return np.zeros(0, dtype=np.float32)
    x_old = np.linspace(0.0, 1.0, num=len(samples), endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=target_length, endpoint=False)
    return np.interp(x_new, x_old, samples).astype(np.float32)
