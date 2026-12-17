# CONTRACTS

Backend/frontend wire contracts for AralAccess. Protocol version **1**.

Status markers: **[P1]** implemented in the Phase 1 skeleton — `[P2]` schema drafted now, implemented in Phase 2. All JSON uses **camelCase** property names (Pydantic `to_camel` aliases on the backend; TypeScript types in `frontend/src/types` mirror these schemas).

## 1. Connection lifecycle [P1]

- WebSocket endpoint: `ws://localhost:8000/ws/transcribe`
- On connect, the server sends a `ready` event:

```json
{ "type": "ready", "protocolVersion": 1, "message": "Connected. Send a start message, then binary audio frames." }
```

- Control messages (client → server, JSON text frames):

| Message | Payload | Server response |
| --- | --- | --- |
| `ping` | `{ "type": "ping" }` | `{ "type": "pong", "timestamp": <epoch seconds> }` |
| `start` | `{ "type": "start", "sourceLanguage": "auto", "targetLanguage": "tl", "sampleRateHz": 16000 }` | `{ "type": "started", "note": "..." }` |
| `stop` | `{ "type": "stop" }` | `{ "type": "stopped", "audioFramesReceived": <int> }` |

- Frontend connection state machine (client-side): `idle → connecting → connected → streaming → error/reconnecting`. Reconnect with exponential backoff (2^attempt seconds, capped at 30 s) [P2].

## 2. Audio streaming (client → server) [P1 drains frames; P2 decodes]

- Binary WebSocket frames carry raw audio: **PCM16 little-endian, mono, 16000 Hz** (or `sampleRateHz` from `start`).
- Recommended chunk: 4000 samples (250 ms) = 8000 bytes per frame.
- Server distinguishes audio (binary frames) from control (JSON text frames). No per-frame acknowledgment.
- REST fallback [P2]: `POST /api/transcribe/file` (multipart audio file) → `TranscriptionResult` for non-streaming use.

## 3. Language selection [P2]

- `start.sourceLanguage`: `"auto"` | `"en"` | `"tl"` | any Whisper-supported code.
- `start.targetLanguage`: `"tl"` | `"en"` | any code the active translation provider supports.
- `GET /api/languages` →

```json
{
  "source": ["auto", "en", "tl"],
  "targets": ["tl", "en"],
  "defaultTarget": "tl",
  "provider": "argos"
}
```

Sources come from Whisper's language list (filtered); targets come from the active translation provider's capabilities.

## 4. Original transcript events [P2]

Partial (streaming preview, may be revised):

```json
{ "type": "transcript.partial", "text": "voltage equals current", "sourceLanguage": "en", "start": 12.4, "end": 14.9 }
```

Final (segment complete — canonical record):

```json
{
  "type": "transcript.final",
  "id": "9f2c1e...",
  "originalText": "Voltage equals current times resistance.",
  "translatedText": "Ang voltage ay katumbas ng current times resistance.",
  "sourceLanguage": "en",
  "targetLanguage": "tl",
  "segments": [{ "start": 12.4, "end": 16.2, "text": "Voltage equals current times resistance." }],
  "createdAt": "2026-12-17T08:00:00+00:00"
}
```

## 5. Translated transcript events [P2]

- Translation rides on `transcript.final.translatedText` (single final event avoids ordering problems). `translatedText` is `null` when the provider is unavailable or source == target.
- Latency budget: translation of a final segment < 3 s (NFR-3). Argos local target < 0.5 s; NVIDIA API is network-bound.
- Taglish: the NVIDIA provider accepts mixed English-Filipino input and normalizes to the target language.

## 6. Lecture context [P2]

Accumulated per-lecture transcript state consumed by concept detection and visualization suggestion.

- `GET /api/context` → `LectureContext`
- `POST /api/context/reset` → clears the active lecture

```json
{
  "lectureId": "lec_20261217_001",
  "segments": [{ "start": 0.0, "end": 4.1, "text": "Good morning class." }],
  "sourceLanguage": "en",
  "targetLanguage": "tl",
  "updatedAt": "2026-12-17T08:05:00+00:00"
}
```

## 7. Concept detection [P2]

- `POST /api/concepts` with optional `{ "lectureId": "...", "text": "..." }` (defaults to active lecture context) →

```json
{
  "concepts": [
    {
      "id": "ohms_law",
      "label": "Ohm's law",
      "category": "physics",
      "confidence": 0.92,
      "keywords": ["voltage", "current", "resistance"],
      "visualizationId": "ohms-law"
    }
  ]
}
```

- Strategy: deterministic keyword matching first (cheap, offline); optional NVIDIA LLM classification for ambiguous cases. `category` ∈ `physics | math | chemistry | biology | cs | general`.

## 8. Visualization configuration [P2]

- `GET /api/visualizations` → static catalog (backend serves config; frontend renders):

```json
{
  "visualizations": [
    {
      "id": "ohms-law",
      "title": "Ohm's Law",
      "description": "Interactive circuit with voltage, current and resistance.",
      "engine": "jsxgraph",
      "conceptTags": ["electricity", "ohms_law", "circuits"],
      "supportsSelection": true,
      "params": { "voltageRange": [0, 24], "resistanceRange": [1, 1000] }
    }
  ]
}
```

- Initial catalog ids: `ohms-law`, `projectile-motion`, `newtons-laws`, `math-functions`, `sorting-algorithms`. Optional later: `logic-gates`, `wave-interference`, `molecular-structures`.
- `engine` ∈ `jsxgraph | svg | canvas`. All rendering and scientific calculation happens in the browser.

## 9. Selectable visualization elements [P2]

Shape fixed by contract so the Visual Question Builder can reference elements; rendered by the frontend.

```json
{
  "elementId": "resistor-r1",
  "visualizationId": "ohms-law",
  "label": "Resistor R1",
  "elementType": "component",
  "metadata": { "role": "resistor", "resistanceOhms": 100 }
}
```

- `elementType` ∈ `component | parameter | region | node`.
- `metadata` is visualizer-specific (physics/math properties). When a student selects an element, the frontend sends the element snapshot (above) to `/api/questions`.

## 10. Question generation [P2]

- `POST /api/questions`:

```json
{
  "visualizationId": "ohms-law",
  "elementId": "resistor-r1",
  "elementLabel": "Resistor R1",
  "elementType": "component",
  "metadata": { "role": "resistor", "resistanceOhms": 100 },
  "intent": "clarify",
  "targetLanguage": "tl",
  "lectureContext": { "recentText": "...last few transcript segments..." }
}
```

- `intent` ∈ `clarify | explain | relate | check | custom`.
- Response:

```json
{
  "questionId": "q_01J...",
  "questionText": "Anong nangyayari sa voltage kapag dinala natin ang resistance?",
  "suggestions": ["...alternative phrasing 1...", "...alternative phrasing 2..."],
  "language": "tl",
  "model": "meta/llama-3.1-8b-instruct",
  "createdAt": "2026-12-17T08:10:00+00:00"
}
```

- The client keeps `questionText` **editable**; TTS/display uses the edited text.

## 11. AI assistant requests [P2]

- `POST /api/assistant/chat`:

```json
{
  "messages": [{ "role": "user", "content": "Explain Ohm's law simply." }],
  "language": "tl",
  "lectureContext": { "recentText": "..." }
}
```

- Response: `{ "reply": "...", "model": "...", "createdAt": "..." }`.
- The system prompt lives server-side; the NVIDIA API key never reaches the frontend.

## 12. Transcript history [P2+]

- `GET /api/transcripts?limit=50&cursor=...` →

```json
{
  "items": [
    {
      "id": "tr_01...",
      "createdAt": "2026-12-17T08:00:00+00:00",
      "sourceLanguage": "en",
      "targetLanguage": "tl",
      "originalText": "...",
      "translatedText": "...",
      "segmentCount": 42
    }
  ],
  "nextCursor": null
}
```

- Storage: SQLite under `backend/app/storage` when persistence is introduced.

## 13. Error and connection states [P1 partial]

- WebSocket error event: `{ "type": "error", "code": "<code>", "message": "<human readable>" }`.

| Code | Phase | Meaning |
| --- | --- | --- |
| `invalid_json` | P1 | Control frame was not valid JSON |
| `unknown_message_type` | P1 | Unsupported control message `type` |
| `model_unavailable` | P2 | Whisper model failed to load |
| `audio_format_unsupported` | P2 | Audio frames did not match declared format |
| `translation_unavailable` | P2 | Translation provider failed or pair missing |
| `rate_limited` | P2 | NVIDIA API quota/rate limit hit |
| `internal_error` | P2 | Unhandled server error |

- HTTP: 422 for validation errors (FastAPI default); 503 when a model is loading or unavailable.
- WebSocket close codes: 1000 normal, 1011 server error. Client reconnects with backoff (see §1).

## 14. Health [P1]

- `GET /health` → `{ "status": "ok", "service": "AralAccess", "version": "0.1.0" }`