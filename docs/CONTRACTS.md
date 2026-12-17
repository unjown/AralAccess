# CONTRACTS

Inline visualization update: `transcript.final` may include `refinedText` when a context-supported scientific correction is applied. `originalText` remains raw ASR; translation uses refined text when present and retains the same segment id. Saved segments expose optional `refinedText`. Existing fields remain unchanged.

Classroom refinement note (2026-12-17): browser tab audio uses `getDisplayMedia` in the frontend and sends the same mono PCM16 WebSocket frames as microphone capture. The backend wire contract did not change. The local scientific glossary refines `translation.final.translatedText` without changing the event shape or original transcript.

Phase 3 note (2026-12-17): the frontend currently consumes the existing endpoints described here. No backend wire contract was changed. Browser integration is not fully validated; see TESTING.md.

Backend/frontend wire contracts for AralAccess. Protocol version **1**. **All endpoints below are implemented and tested** (Phase 2, 2026-12-17 — see docs/TESTING.md).

Conventions:

- All JSON uses **camelCase** property names (Pydantic `to_camel` aliases on the backend; TypeScript types in `frontend/src/types` should mirror these schemas).
- Error responses always use the envelope `{ "error": { "code": "...", "message": "...", "details": ... } }`.
- Timestamps are ISO-8601 UTC. Durations are seconds (float).
- Language codes: `en`, `tl` (Filipino/Tagalog), `auto`. **`fil` is accepted as an alias of `tl`** at every language input and normalized server-side. Whisper's full 100-language list is exposed via `GET /languages` (source side only).
- The API key never reaches the frontend; LLM calls go through the backend only.

## 1. WebSocket connection lifecycle

Endpoint: `ws://localhost:8000/ws/transcribe`

### Server → client events

On connect the server sends `ready`:

```json
{ "type": "ready", "protocolVersion": 1, "message": "Connected. Send a start message, then binary audio frames." }
```

Control acknowledgements:

| Event | Payload | When |
| --- | --- | --- |
| `started` | `{ "type": "started", "lectureId": "lec_20261217_001", "note": "..." }` | After a valid `start`; **`lectureId` is where the frontend learns the session id** |
| `paused` | `{ "type": "paused", "flushedSegments": 2, "note": "Incoming audio frames are dropped while paused." }` | After `pause` (tail of speech is flushed to finals first) |
| `resumed` | `{ "type": "resumed", "droppedFramesWhilePaused": 37 }` | After `resume` |
| `stopped` | `{ "type": "stopped", "audioFramesReceived": 412, "flushedSegments": 1 }` | After `stop` (remainder transcribed once) |
| `pong` | `{ "type": "pong" }` | After `ping` |

### Client → server messages (JSON text frames)

| Message | Payload | Notes |
| --- | --- | --- |
| `start` | `{ "type": "start", "sourceLanguage": "auto", "targetLanguage": "tl", "sampleRateHz": 16000, "subject": "Physics", "lectureId": null }` | `subject` and `lectureId` optional. Omit `lectureId` to create a new lecture; pass an existing id to attach. |
| `pause` | `{ "type": "pause" }` | Flushes pending speech to finals; incoming audio frames are dropped (counted) until `resume` |
| `resume` | `{ "type": "resume" }` | |
| `stop` | `{ "type": "stop" }` | Flushes remainder, then `stopped`. Socket closes after. |
| `ping` | `{ "type": "ping" }` | Keepalive |

Client state machine: `idle → connecting → ready → streaming ⇄ paused → stopped`. On unexpected close, reconnect with exponential backoff (2^attempt seconds, capped at 30 s) and send a fresh `start`. Server close codes: **1000** normal, **1011** server error (e.g. model failed to load — an `error` event with code `model_unavailable` is sent first).

## 2. Audio streaming (client → server)

- Binary WebSocket frames carry raw audio: **PCM16 little-endian, mono**. Declare the rate in `start.sampleRateHz`; 16000 is native, other rates (e.g. 22050, 44100, 48000) are linearly resampled to 16 kHz server-side.
- Recommended chunk: 4000 samples (250 ms) = 8000 bytes per frame.
- Odd-length frames are accepted; the dangling byte is carried to the next frame. A frame that cannot be decoded yields an `error` event (`audio_format_unsupported`) and is dropped.
- Frames sent before `start` are ignored; frames sent while `paused` are dropped and counted (reported in `resumed`).
- No per-frame acknowledgment.
- Buffer is bounded (`WHISPER_MAX_BUFFER_SECONDS`, default 300 s); extreme backlog trims the oldest audio and advances the watermark (logged server-side).

## 3. Transcript events (server → client)

Partial (streaming preview; may be revised before final):

```json
{ "type": "transcript.partial", "text": "voltage equals current", "sourceLanguage": "en", "start": 12.4, "end": 14.9 }
```

Final (segment complete — canonical record; **emitted immediately, never waits for translation**):

```json
{
  "type": "transcript.final",
  "id": "9f2c1e...",
  "originalText": "Voltage equals current times resistance.",
  "translatedText": null,
  "translationStatus": "pending",
  "sourceLanguage": "en",
  "targetLanguage": "tl",
  "segments": [{ "start": 12.4, "end": 16.2, "text": "Voltage equals current times resistance." }],
  "createdAt": "2026-12-17T08:00:00+00:00"
}
```

`translationStatus` ∈ `pending | complete | skipped | unavailable | failed`:

- `pending` — translation queued; `translation.final` will arrive later keyed by `id`.
- `complete` — translated inline (`translatedText` filled) because of a cache hit or instant provider.
- `skipped` — source == target (or source unresolved); no translation will arrive.
- `unavailable` — provider down or queue overloaded; no translation will arrive.
- `failed` — translation errored (see `translation.failed` for the code).

## 4. Translation events (server → client)

Translation is asynchronous so captions stay responsive (NFR-3: < 3 s budget; Argos warm is ~0.2–0.6 s, cold first call ~13 s).

```json
{
  "type": "translation.final",
  "transcriptId": "9f2c1e...",
  "translatedText": "Katumbas ang boltahe ng current times resistance.",
  "provider": "argos",
  "providerType": "local",
  "status": "complete",
  "latencyMs": 214,
  "createdAt": "2026-12-17T08:00:01+00:00"
}
```

Failure:

```json
{ "type": "translation.failed", "transcriptId": "9f2c1e...", "code": "translation_timeout", "message": "...", "provider": "argos", "createdAt": "..." }
```

`translation.failed.code` ∈ `translation_timeout | translation_error | translation_unavailable | translation_overloaded`. The frontend matches `transcriptId` to the originating `transcript.final.id` and updates that caption in place. Provider switching is explicit via `TRANSLATION_PROVIDER` config — the server **never silently falls back** to a cloud provider; `providerType` tells the UI whether the result was `local` or `cloud`. Results are cached (LRU, key = provider+pair+text) so repeated segments skip the provider.

## 5. Concept events (server → client)

Emitted when the active concept changes during a live session (throttled, hysteresis-guarded — isolated keywords do not flip the active visualization):

```json
{
  "type": "concept.detected",
  "concept": {
    "id": "ohms_law",
    "label": "Ohm's law",
    "category": "physics",
    "confidence": 0.95,
    "keywords": ["voltage", "current", "resistance"],
    "visualizationId": "ohms-law"
  },
  "active": true,
  "createdAt": "2026-12-17T08:00:05+00:00"
}
```

`category` ∈ `physics | math | chemistry | biology | cs | general`. The frontend may ignore this and let the student pick a visualization manually; `visualizationId` is a suggestion only.

## 6. Meta endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Liveness only: `{ "status": "ok", "service": "AralAccess", "version": "0.1.0" }` |
| `GET /ready` | Readiness: `{ "status": "ready"\|"degraded", "checks": [{ "name": "transcription"\|"database"\|"translation", "status": "ok"\|"degraded"\|"error", "detail": "..." }] }`. Returns **503 while models are still loading** — poll this before opening the WS. |
| `GET /providers` | `{ "transcription": {...}, "translation": {...}, "llm": {...} }` where each is `{ "name", "type": "local"\|"cloud", "status": "ready"\|"loading"\|"unavailable", "detail", "model" }` |
| `GET /languages` | See below |

`GET /languages` response (active provider = argos):

```json
{
  "sources": ["auto", "en", "tl", "...98 more Whisper codes..."],
  "targets": ["tl", "en"],
  "defaultSource": "auto",
  "defaultTarget": "tl",
  "provider": "argos",
  "providers": [
    { "name": "argos", "type": "local", "available": true, "installedPairs": [{ "source": "en", "target": "tl" }, { "source": "tl", "target": "en" }], "note": "Local offline engine. No Taglish code-switch handling; one pair per installed model." },
    { "name": "nvidia", "type": "cloud", "available": true, "installedPairs": [], "note": "Cloud LLM translation; Taglish-aware. Pairs beyond en/tl unverified." }
  ],
  "note": "fil is an alias of tl."
}
```

`targets` reflect the **active** provider's real capabilities — never hardcode languages in the frontend; read this endpoint.

## 7. Lecture sessions and history

SQLite storage under `backend/app/storage/` (WAL). Raw microphone audio is **never** stored — transcript text only.

| Endpoint | Body / query | Response |
| --- | --- | --- |
| `POST /api/sessions` | `{ "sourceLanguage"?: "auto", "targetLanguage"?: "tl", "subject"?: string }` | `201` `SessionSummary` (creates a DB row; does not attach the active context) |
| `GET /api/sessions?limit=50` | | `{ "sessions": [SessionSummary] }` |
| `GET /api/sessions/{id}` | | `SessionDetail` (below); 404 `not_found` |
| `DELETE /api/sessions/{id}` | | `{ "deleted": true }`; resets active context if it was the active lecture |
| `POST /api/sessions/{id}/reset` | | Deletes that lecture's segments/concepts/questions/visualizations; resets context if active |
| `GET /api/sessions/{id}/export?format=json\|txt` | | JSON download or plain-text transcript; other formats → 422 |
| `POST /api/sessions/{id}/summarize` | | LLM summary; `{ "lectureId", "summary", "model", "createdAt" }`; 503 `model_unavailable` without an API key |
| `POST /api/sessions/{id}/questions` | `{ "text", "language", "source"?, "visualizationId"?, "elementId"?, "intent"?, "approved"?: true }` | `{ "saved": true, "id": "q_..." }` — **call this only after the student approves a question** |
| `POST /api/sessions/{id}/visualizations` | `{ "visualizationId", "params": {...}, "elementId"?, "language"?, "selectedElement"? }` | Validates params (422 on invalid), saves config, sets it as the context's active visualization |

`SessionSummary`:

```json
{
  "id": "lec_20261217_001",
  "createdAt": "...", "updatedAt": "...",
  "subject": "Physics",
  "sourceLanguage": "en", "targetLanguage": "tl",
  "status": "active",
  "segmentCount": 42
}
```

`SessionDetail` = `{ "session": SessionSummary, "segments": [StoredSegment], "concepts": [ConceptHit], "questions": [StoredQuestion], "visualizations": [StoredVisualization], "summary": string|null }`.

`StoredSegment`: `{ "id", "start", "end", "text", "translatedText", "sourceLanguage", "targetLanguage", "translationStatus", "createdAt" }`.
`StoredQuestion`: `{ "id", "text", "language", "source", "visualizationId", "elementId", "intent", "approved", "createdAt" }`.
`StoredVisualization`: `{ "id", "visualizationId", "config": {...}, "createdAt" }`.

## 8. Transcript feed

`GET /api/transcripts?limit=50&cursor=0&lectureId=lec_20261217_001` →

```json
{
  "items": [
    { "id": "tr_...", "createdAt": "...", "sourceLanguage": "en", "targetLanguage": "tl", "originalText": "...", "translatedText": "...", "segmentCount": 1 }
  ],
  "nextCursor": 148
}
```

Items are per-segment rows, newest first (`segmentCount` is 1 per item). `nextCursor` is an integer rowid or `null` when exhausted. `lectureId` is an optional filter.

## 9. Lecture context

The bounded rolling context consumed by concepts, questions and the assistant (last 60 segments; LLM prompts use the last 12 segments / ≤ 4000 chars).

- `GET /api/context` →

```json
{
  "lectureId": "lec_20261217_001",
  "createdAt": "...", "updatedAt": "...",
  "sourceLanguage": "en", "targetLanguage": "tl",
  "subject": "Physics",
  "segments": [LectureSegment],
  "activeConcept": ConceptHit,
  "recentConcepts": [ConceptHit],
  "terminology": ["voltage", "resistance"],
  "selectedElement": { "visualizationId": "ohms-law", "elementId": "resistor", "label": "Resistor", "elementType": "component", "metadata": {} },
  "activeVisualization": { "visualizationId": "ohms-law", "parameters": { "voltage": 5, "resistance": 100 } },
  "recentQuestions": ["..."]
}
```

`LectureSegment` = `{ "id", "start", "end", "text", "translatedText", "translationStatus", "sourceLanguage", "targetLanguage", "createdAt" }`. Works without an active lecture if a visualization/element was configured standalone (`lectureId` null).

- `POST /api/context/reset` → clears the active lecture, concept state, selected element and active visualization.

## 10. Concept detection

`POST /api/concepts` with optional `{ "lectureId": "...", "text": "..." }` (defaults to the active lecture's last segments) →

```json
{
  "concepts": [
    { "id": "ohms_law", "label": "Ohm's law", "category": "physics", "confidence": 0.92, "keywords": ["voltage", "current", "resistance"], "visualizationId": "ohms-law" }
  ],
  "activeConceptId": "ohms_law",
  "source": "dictionary"
}
```

`source` ∈ `dictionary | llm | none`. Strategy: deterministic bilingual keyword matching first (EN + FIL/Taglish loanwords); the NVIDIA classifier runs **only** when the dictionary found nothing and a 30 s cooldown elapsed. Concepts: `ohms_law`, `projectile_motion`, `newtons_laws`, `mathematical_functions`, `sorting_algorithms`, plus optional `logic_gates`, `wave_interference`, `molecular_structures`.

## 11. Visualization registry and configuration

`GET /api/visualizations` → full bilingual catalog (backend serves config; **frontend renders and computes**):

```json
{
  "visualizations": [
    {
      "id": "ohms-law",
      "title": "Ohm's Law", "titleTl": "Batas ni Ohm",
      "description": "...", "descriptionTl": "...",
      "concept": "electricalResistance",
      "subject": "Physics",
      "engine": "jsxgraph",
      "conceptTags": ["electricity", "ohms_law", "circuits"],
      "params": [
        { "name": "voltage", "type": "number", "min": 0, "max": 24, "step": 0.5, "default": 5, "unit": "V", "options": null, "labelEn": "Voltage", "labelTl": "Boltahe" },
        { "name": "resistance", "type": "number", "min": 1, "max": 1000, "step": 1, "default": 100, "unit": "Ω", "options": null, "labelEn": "Resistance", "labelTl": "Resistansiya" }
      ],
      "elements": [
        { "id": "resistor", "labelEn": "Resistor", "labelTl": "Resistor", "descriptionEn": "...", "descriptionTl": "...", "elementType": "component", "metadata": { "role": "resistor" }, "selectable": true }
      ],
      "supportedIntents": ["why", "how", "what_if", "explain", "example", "repeat", "compare", "dont_understand", "custom"],
      "terminology": { "en": ["voltage", "current", "resistance"], "tl": ["boltahe", "koryente", "resistansiya"] }
    }
  ]
}
```

Catalog ids: `ohms-law`, `projectile-motion`, `newtons-laws`, `math-functions`, `sorting-algorithms`. `engine` ∈ `jsxgraph | svg | canvas`. `param.type` ∈ `number | integer | boolean | enum` (enum carries `options`). `elementType` ∈ `component | parameter | region | node`.

`POST /api/visualizations/config` — strict validation; invalid params → **422** with `details: [{ "field", "message" }]`:

```json
// request
{ "visualizationId": "ohms-law", "params": { "voltage": 5, "resistance": 100 }, "elementId": "resistor", "language": "tl" }
// response
{
  "visualizationId": "ohms-law",
  "concept": "electricalResistance",
  "language": "tl",
  "parameters": { "voltage": 5, "resistance": 100 },
  "selectedElement": { "id": "resistor", "label": "Resistor", "description": "...", "elementType": "component" },
  "selectableElements": [ { "id": "battery", "label": "Bolya/Battery", ... }, ... ],
  "defaultsApplied": [],
  "adjustments": []
}
```

Unknown visualizationId → 404. Unknown params → 422. Out-of-range/wrong-type → 422 with per-field details. Missing params fall back to defaults (listed in `defaultsApplied`). This also updates the lecture context's active visualization + selected element. The LLM never generates executable code or expressions; any LLM-produced config would pass through server-side coercion (clamp/drop) before this same validation.

## 12. Visual Question Builder

`POST /api/questions` — generates suggestions only. **Nothing is spoken, sent or submitted automatically; the student must approve.** Persist approved questions via `POST /api/sessions/{id}/questions`.

```json
// request
{
  "visualizationId": "ohms-law",
  "elementId": "resistor",
  "elementLabel": "Resistor",
  "elementType": "component",
  "metadata": {},
  "params": { "voltage": 5, "resistance": 100 },
  "intent": "what_if",
  "targetLanguage": "tl",
  "keywords": [],
  "lectureId": "lec_20261217_001",
  "lectureContext": null,
  "customQuestion": null
}
// response
{
  "questionId": "q_5f3c...",
  "questionText": "Anong nangyayari sa koryente kapag tumaas ang resistance?",
  "suggestions": [
    { "text": "Anong nangyayari sa koryente kapag tumaas ang resistance?", "source": "template" },
    { "text": "...", "source": "template" },
    { "text": "...", "source": "template" }
  ],
  "language": "tl",
  "model": null,
  "source": "template",
  "createdAt": "..."
}
```

- Canonical `intent` ∈ `why | how | what_if | explain | example | repeat | compare | dont_understand | custom`. Legacy aliases accepted and mapped: `clarify`→`explain`, `relate`→`compare`, `check`→`why`.
- `targetLanguage` ∈ `en | tl | taglish` (Taglish output keeps scientific terms in English).
- Deterministic per-concept × intent templates (EN + FIL) are the fast path (`source: "template"`). The LLM is used for `custom` intent, student keywords, or unsupported concepts; `source` then is `llm` or `hybrid` and `model` names the LLM. Template output is always available offline.
- Up to 3 suggestions; `questionText` is the primary (first) suggestion — keep it editable client-side.
- Invalid intent → 422; unknown visualizationId → treated as generic templates (no 404), element label resolved from the registry when possible.

## 13. AAC vocabulary

`GET /api/aac/vocabulary?language=tl&conceptId=ohms_law&keywords=voltage,resistance` →

```json
{
  "language": "tl",
  "records": [
    { "id": "aac_yes", "label": "Oo", "category": "basic", "iconId": "check", "language": "tl", "relatedConcept": null },
    { "id": "aac_why", "label": "Bakit", "category": "question_word", "iconId": "question", "language": "tl", "relatedConcept": null },
    { "id": "aac_understand", "label": "Naiintindihan ko", "category": "comprehension", "iconId": "thumbs_up", "language": "tl", "relatedConcept": null },
    { "id": "concept_ohms_law", "label": "Ohm's law / Batas ni Ohm", "category": "concept", "iconId": "bolt", "language": "tl", "relatedConcept": "ohms_law" },
    { "id": "term_ohms-law_voltage", "label": "Boltahe", "category": "lesson_terminology", "iconId": "bolt", "language": "tl", "relatedConcept": "ohms_law" },
    { "id": "comp_ohms-law_resistor", "label": "Resistor", "category": "component", "iconId": "chip", "language": "tl", "relatedConcept": "ohms_law" }
  ],
  "categories": ["basic", "question_word", "comprehension", "concept", "lesson_terminology", "component"],
  "lectureId": "lec_20261217_001"
}
```

Categories: `basic` (yes/no/help/repeat/stop), `question_word` (why/what/how/when), `comprehension` (understand/confused/difficult/explain), plus lesson-enriched `concept`, `lesson_terminology` and `component` records derived from the detected concept and active visualization. `keywords` (comma-separated) filters the enriched records. Unknown language falls back to `en`. Records are stable, deterministic and editable — the grid is custom; no external AAC platform required.

## 14. Lesson-aware AI assistant

`POST /api/assistant/chat`:

```json
// request
{
  "messages": [{ "role": "user", "content": "Explain Ohm's law simply." }],
  "language": "tl",
  "lectureId": "lec_20261217_001",
  "lessonText": null,
  "includeContext": true
}
// response
{
  "reply": "...",
  "model": "nvidia/nemotron-3.5-bolt-e4b",
  "createdAt": "...",
  "references": [{ "segmentId": "tr_...", "start": 12.4, "end": 16.2, "text": "..." }],
  "usedContext": true
}
```

- The system prompt lives server-side. Lecture transcripts and `lessonText` are wrapped as **untrusted data, not instructions** (prompt-injection hardened).
- Context is the bounded rolling lecture context (last 12 segments). `references` are deterministic (segments actually included), not LLM-invented.
- 503 `model_unavailable` when no API key is configured.

`POST /api/assistant/stream` — same request body; response is **SSE** (`text/event-stream`):

```
event: delta
data: {"text": "Ang "}

event: done
data: {"references": [], "model": "nvidia/nemotron-3.5-bolt-e4b", "createdAt": "..."}

event: error
data: {"code": "internal_error", "message": "..."}
```

Client disconnect cancels the generator (an in-flight upstream request may still complete server-side; its output is discarded).

## 15. Development / demonstration test paths

Clearly marked as **not** live microphone input (responses carry `mode` + `note`):

- `POST /api/transcribe/file` — multipart audio upload (wav/mp3/ogg via PyAV; size cap `MAX_UPLOAD_MB`, default 25 → 413 `payload_too_large`). Response `TranscriptionResult`: `{ "mode": "file_upload", "originalText", "sourceLanguage", "segments", "audioDurationSeconds", "transcribeSeconds", "translatedText", "translationStatus", "provider", "providerType", "concepts", "note" }`.
- `POST /api/transcribe/text` — `{ "text": "...", "sourceLanguage": "auto", "targetLanguage": "tl", "lectureId": null }` → same shape with `"mode": "text_input"`. `sourceLanguage: "auto"` uses a deterministic marker-word heuristic (not Whisper).

These paths exist for development, demonstrations and recovery when a mic is unavailable. They never masquerade as live input.

## 16. Errors and status codes

WebSocket error event: `{ "type": "error", "code": "<code>", "message": "<human readable>" }`.

| Code | Where | Meaning |
| --- | --- | --- |
| `invalid_json` | WS | Control frame was not valid JSON |
| `unknown_message_type` | WS | Unsupported control message `type` |
| `invalid_state` | WS | e.g. `pause` before `start` |
| `audio_format_unsupported` | WS | Audio frame could not be decoded |
| `model_unavailable` | WS / HTTP 503 | Whisper model failed to load (WS then closes 1011) |
| `translation_timeout` / `translation_error` / `translation_unavailable` / `translation_overloaded` | `translation.failed` | Translation pipeline failure reasons |
| `validation_error` | HTTP 422 | Request body/query validation (with `details`) |
| `not_found` | HTTP 404 | Unknown session/visualization |
| `payload_too_large` | HTTP 413 | Upload exceeds `MAX_UPLOAD_MB` |
| `rate_limited` | HTTP 429 | Upstream quota/rate limit |
| `internal_error` | HTTP 500 / WS | Unhandled server error |

HTTP status mapping: 422 validation, 404 not found, 413 payload, 429 rate limit, 503 model loading/unavailable, 500 internal. `/ready` returns 503 with `status: "degraded"` while models load.

## 17. Frontend integration quick reference

Event order during a live session:

```
ready
→ (client) start
→ started {lectureId}                     ← store lectureId
→ transcript.partial ...                  ← live caption preview (replaceable)
→ transcript.final {translationStatus}    ← append caption; show "translating…" when pending
→ concept.detected?                       ← optional: suggest visualization (hysteresis-guarded)
→ translation.final | translation.failed  ← match by transcriptId, update caption in place
→ (client) pause/resume/stop ...
→ stopped                                 ← session ended; flush UI state
```

Rules for the frontend:

1. Poll `GET /ready` before opening the WS (models may still be warming up).
2. Read languages from `GET /languages`; never hardcode.
3. Render `transcript.final.originalText` immediately; update with `translation.final.translatedText` when it arrives.
4. Never auto-send/auto-speak a generated question — the student edits and approves; then persist with `POST /api/sessions/{id}/questions`.
5. Reconnect with exponential backoff; a dropped socket loses at most the unpersisted tail (segments are persisted server-side as finals arrive).
