import asyncio
import json
import os
import tempfile
from typing import Optional

from fastapi import APIRouter, File, Query, UploadFile
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.core.errors import ModelUnavailableError, NotFoundError, PayloadTooLargeError, ValidationError
from app.core.languages import normalize_language_code
from app.models.events import new_id, utc_now_iso
from app.models.schemas import (
    AacResponse,
    AssistantChatRequest,
    AssistantChatResponse,
    ConceptsRequest,
    ConceptsResponse,
    QuestionsRequest,
    QuestionsResponse,
    TranscribeFileResponse,
    TranscribeTextRequest,
    TranscribeTextResponse,
    VisualizationCatalogResponse,
    VisualizationConfigRequest,
    VisualizationConfigResponse,
    VisualizationDefinition,
    ConfiguredElement,
)
from app.services.assistant import service as assistant_service
from app.services.communication import aac as aac_service
from app.services.communication.questions import generate_questions
from app.services.concepts.detector import concept_detector, concept_hit_from_match, detect_for_text
from app.services.context.store import context_store
from app.services.language.detection import detect_language
from app.services.translation.manager import translation_manager
from app.services.transcription.engine import transcription_service
from app.services.visualization import registry

router = APIRouter(prefix="/api", tags=["learning"])


@router.post("/concepts", response_model=ConceptsResponse)
async def detect_concepts_endpoint(request: ConceptsRequest) -> ConceptsResponse:
    text = request.text
    if not text:
        lecture_id = request.lecture_id
        if lecture_id is None:
            state = context_store.active
            lecture_id = state.lecture_id if state else None
        if lecture_id is None:
            raise ValidationError("Provide 'text' or an active lecture with transcripts.")
        from app.storage import repository

        segments = repository.get_segments(lecture_id)
        if not segments:
            raise ValidationError(f"Lecture '{lecture_id}' has no transcript segments.")
        text = " ".join(segment["text"] for segment in segments[-10:])
    outcome = await asyncio.to_thread(detect_for_text, text)
    concepts = [concept_hit_from_match(match) for match in outcome.matches]
    return ConceptsResponse(concepts=concepts, active_concept_id=concept_detector.active_id, source=outcome.source)


@router.get("/visualizations", response_model=VisualizationCatalogResponse)
async def visualization_catalog() -> VisualizationCatalogResponse:
    definitions = [
        VisualizationDefinition(
            id=definition.id,
            title=definition.title,
            title_tl=definition.title_tl,
            description=definition.description,
            description_tl=definition.description_tl,
            concept=definition.concept,
            subject=definition.subject,
            engine=definition.engine,
            concept_tags=list(definition.concept_tags),
            params=[
                {
                    "name": p.name,
                    "type": p.type,
                    "min": p.min,
                    "max": p.max,
                    "step": p.step,
                    "default": p.default,
                    "unit": p.unit,
                    "options": list(p.options) if p.options else None,
                    "label_en": p.label_en,
                    "label_tl": p.label_tl,
                }
                for p in definition.params
            ],
            elements=[
                {
                    "id": e.id,
                    "label_en": e.label_en,
                    "label_tl": e.label_tl,
                    "description_en": e.description_en,
                    "description_tl": e.description_tl,
                    "element_type": e.element_type,
                    "metadata": e.metadata,
                    "selectable": e.selectable,
                }
                for e in definition.elements
            ],
            supported_intents=list(definition.supported_intents),
            terminology={key: list(values) for key, values in definition.terminology.items()},
        )
        for definition in registry.list_visualizations()
    ]
    return VisualizationCatalogResponse(visualizations=definitions)


@router.post("/visualizations/config", response_model=VisualizationConfigResponse)
async def visualize_config(request: VisualizationConfigRequest) -> VisualizationConfigResponse:
    definition = registry.get_visualization(request.visualization_id)
    if definition is None:
        raise NotFoundError(f"Unknown visualization '{request.visualization_id}'.")
    resolved, defaults_applied = registry.validate_params(definition, request.params)
    selected = None
    if request.element_id:
        element = registry.get_element(definition, request.element_id)
        if element is None:
            raise ValidationError(f"Unknown element '{request.element_id}' for visualization '{definition.id}'.")
        label = element.label_en if request.language == "en" else element.label_tl
        selected = ConfiguredElement(id=element.id, label=label, description=element.description_en if request.language == "en" else element.description_tl, element_type=element.element_type)
    language_key = "en" if request.language == "en" else "tl"
    selectable = [
        ConfiguredElement(
            id=element.id,
            label=element.label_en if request.language == "en" else element.label_tl,
            description=element.description_en if request.language == "en" else element.description_tl,
            element_type=element.element_type,
        )
        for element in definition.elements
        if element.selectable
    ]
    config = {
        "visualizationId": definition.id,
        "concept": definition.concept,
        "parameters": resolved,
        "elementId": request.element_id,
    }
    context_store.set_active_visualization(config)
    if selected:
        context_store.set_selected_element(
            definition.id,
            {"elementId": selected.id, "label": selected.label, "elementType": selected.element_type},
        )
    return VisualizationConfigResponse(
        visualization_id=definition.id,
        concept=definition.concept,
        language=request.language,
        parameters=resolved,
        selected_element=selected,
        selectable_elements=selectable,
        defaults_applied=defaults_applied,
    )


@router.post("/questions", response_model=QuestionsResponse)
async def build_questions(request: QuestionsRequest) -> QuestionsResponse:
    lecture_context = request.lecture_context
    if lecture_context is None:
        lecture_context = context_store.rolling_prompt_context()
    generated = await generate_questions(
        intent=request.intent,
        target_language=request.target_language,
        visualization_id=request.visualization_id,
        element_id=request.element_id,
        element_label=request.element_label,
        params=request.params,
        keywords=request.keywords,
        lecture_context=lecture_context,
        custom_question=request.custom_question,
    )
    return QuestionsResponse(
        question_id=new_id("q"),
        question_text=generated.question_text,
        suggestions=generated.suggestions,
        language=request.target_language,
        model=generated.model,
        source=generated.source,
    )


@router.get("/aac/vocabulary", response_model=AacResponse)
async def aac_vocabulary(
    language: str = Query("en"),
    concept_id: Optional[str] = Query(None),
    keywords: Optional[str] = Query(None, description="Comma-separated keywords to filter lesson terminology."),
) -> AacResponse:
    language_code = "en" if language not in ("tl", "taglish") else language
    keyword_list = [k.strip() for k in keywords.split(",")] if keywords else None
    records = aac_service.build_vocabulary(language_code, concept_id=concept_id, keywords=keyword_list)
    categories = sorted({record.category for record in records})
    lecture_id = context_store.active.lecture_id if context_store.active else None
    return AacResponse(language=language_code, records=records, categories=categories, lecture_id=lecture_id)


@router.post("/assistant/chat", response_model=AssistantChatResponse)
async def assistant_chat(request: AssistantChatRequest) -> AssistantChatResponse:
    if not get_settings().nvidia_api_key:
        raise ModelUnavailableError("No LLM provider is configured. Set NVIDIA_API_KEY.")
    try:
        return await assistant_service.chat(
            messages=request.messages,
            language=request.language,
            lesson_text=request.lesson_text,
            include_context=request.include_context,
        )
    except assistant_service.LlmUnavailableError as exc:
        raise ModelUnavailableError(str(exc))


@router.post("/assistant/stream")
async def assistant_stream(request: AssistantChatRequest) -> StreamingResponse:
    if not get_settings().nvidia_api_key:
        raise ModelUnavailableError("No LLM provider is configured. Set NVIDIA_API_KEY.")

    async def event_source():
        try:
            async for delta in assistant_service.stream_chat(
                messages=request.messages,
                language=request.language,
                lesson_text=request.lesson_text,
                include_context=request.include_context,
            ):
                yield f"event: delta\ndata: {json.dumps({'text': delta})}\n\n"
            references = [ref.model_dump(by_alias=True, mode="json") for ref in assistant_service.segment_references(request.include_context)]
            yield f"event: done\ndata: {json.dumps({'references': references, 'model': get_settings().nvidia_chat_model, 'createdAt': utc_now_iso()})}\n\n"
        except assistant_service.LlmUnavailableError as exc:
            yield f"event: error\ndata: {json.dumps({'code': 'model_unavailable', 'message': str(exc)})}\n\n"
        except Exception as exc:
            yield f"event: error\ndata: {json.dumps({'code': 'internal_error', 'message': str(exc)})}\n\n"

    return StreamingResponse(event_source(), media_type="text/event-stream")


@router.post("/transcribe/file", response_model=TranscribeFileResponse)
async def transcribe_file(file: UploadFile = File(...)) -> TranscribeFileResponse:
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    suffix = os.path.splitext(file.filename or "upload")[1] or ".wav"
    temp_path: Optional[str] = None
    total = 0
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_path = temp_file.name
            while True:
                chunk = await file.read(1024 * 256)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise PayloadTooLargeError(f"Upload exceeds {settings.max_upload_mb} MB limit.")
                temp_file.write(chunk)
        if total == 0:
            raise ValidationError("Uploaded file is empty.")
        result = await asyncio.to_thread(transcription_service.transcribe_file, temp_path)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
    source_language = result.language or "auto"
    target_language = normalize_language_code(settings.translation_target_lang) or settings.translation_target_lang
    translated: Optional[str] = None
    translation_status = "skipped"
    provider_name: Optional[str] = None
    provider_type: Optional[str] = None
    if result.text and source_language != target_language and source_language != "auto":
        outcome = await translation_manager.translate(result.text, source_language, target_language)
        translated = outcome.text
        translation_status = outcome.status
        provider_name = outcome.provider
        provider_type = outcome.provider_type
    concepts = []
    if result.text:
        outcome = await asyncio.to_thread(detect_for_text, result.text, False)
        concepts = [concept_hit_from_match(match) for match in outcome.matches]
    from app.models.events import TranscriptSegment

    return TranscribeFileResponse(
        original_text=result.text,
        source_language=source_language,
        segments=[TranscriptSegment(start=s.start, end=s.end, text=s.text) for s in result.segments],
        audio_duration_seconds=result.audio_duration_seconds,
        transcribe_seconds=result.transcribe_seconds,
        translated_text=translated,
        translation_status=translation_status,
        provider=provider_name,
        provider_type=provider_type,
        concepts=concepts,
    )


@router.post("/transcribe/text", response_model=TranscribeTextResponse)
async def transcribe_text(request: TranscribeTextRequest) -> TranscribeTextResponse:
    source = request.source_language
    if source == "auto":
        source = detect_language(request.text) or "auto"
    else:
        source = normalize_language_code(source) or source
    target = normalize_language_code(request.target_language) or request.target_language
    translated: Optional[str] = None
    translation_status = "skipped"
    provider_name: Optional[str] = None
    provider_type: Optional[str] = None
    if source != "auto" and source != target:
        outcome = await translation_manager.translate(request.text, source, target)
        translated = outcome.text
        translation_status = outcome.status
        provider_name = outcome.provider
        provider_type = outcome.provider_type
    outcome = await asyncio.to_thread(detect_for_text, request.text, False)
    concepts = [concept_hit_from_match(match) for match in outcome.matches]
    return TranscribeTextResponse(
        original_text=request.text,
        source_language=source,
        translated_text=translated,
        translation_status=translation_status,
        provider=provider_name,
        provider_type=provider_type,
        concepts=concepts,
    )