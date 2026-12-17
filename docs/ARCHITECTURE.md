# ARCHITECTURE

Phase 3 note (2026-12-17): the current frontend is a single `App.tsx` implementation using SVG diagrams and browser ScriptProcessor audio capture. The feature split and AudioWorklet architecture below describe the target design, not the current implementation. The current implementation requires modularization and an AudioWorklet before release.

## 1. System overview

```
┌────────────────────────── Browser (React + TS + Vite) ──────────────────────────┐
│  Mic capture (AudioWorklet, PCM16 16 kHz mono)                                   │
│    │                                                                             │
│    ▼                                                                             │
│  WebSocket client ──────────────► /ws/transcribe ─────────┐                      │
│    ▲                                                      │                      │
│  Caption UI ◄── transcript.partial / transcript.final ◄── │                      │
│    │                                                      │                      │
│  Visualization panel (JSXGraph / SVG / Canvas)            │                      │
│    │ selectable elements + metadata                       │                      │
│    ▼                                                      │                      │
│  Question Builder (editable) ──► REST /api/questions ──┐  │                      │
│    ▼                                                  │  │                      │
│  TTS (Web Speech API speechSynthesis)                 │  │                      │
└───────────────────────────────────────────────────────│──│──────────────────────┘
                                                        │  │
┌────────────────────────── Backend (FastAPI) ──────────▼──▼──────────────────────┐
│  /ws/transcribe  ──► VAD segmentation (Silero via faster-whisper vad_filter)    │
│                       └─► faster-whisper (CTranslate2, CPU INT8)  [offline]     │
│                            └─► translation provider (replaceable)               │
│                                 ├─ Argos Translate (OPUS-MT en↔tl)  [offline]   │
│                                 └─ NVIDIA LLM API (Taglish-aware)   [internet]  │
│  /api/concepts ──► deterministic keyword concepts + optional NVIDIA classify    │
│  /api/visualizations ──► static catalog (frontend renders)                      │
│  /api/questions ──► NVIDIA LLM question composition (editable client-side)      │
│  /api/assistant ──► NVIDIA LLM chat                                              │
│  /health ──► liveness                                                            │
└──────────────────────────────────────────────────────────────────────────────────┘
```

## 2. Frontend architecture

- **Stack:** React 19, TypeScript, Vite 8, Tailwind CSS 4, Zustand, JSXGraph 1.14, math.js 15, SVG/Canvas. shadcn/ui deferred (not needed for Phase 1 scaffold).
- **Layout:** `src/features/{listen,speak,visualize,ask,lessons}` map to LVC workflow steps; `src/components` for shared UI; `src/services` for API/WS clients; `src/stores` for Zustand state; `src/types` for shared TS types mirroring `docs/CONTRACTS.md`.
- **Feature split:**
    - `listen` — mic capture, streaming, caption display (original + translated).
    - `speak` — communication grid + TTS output.
    - `visualize` — visualization catalog, JSXGraph renderers, selectable element overlay.
    - `ask` — Visual Question Builder (component + intent → editable question).
    - `lessons` — transcript history and lesson review.
- Scientific calculations and visualization rendering happen **in the browser** (per resource-optimization policy).

## 3. Backend architecture (implemented in Phase 2)

- **Stack:** Python 3.11.9 venv, FastAPI, WebSocket, Pydantic v2, faster-whisper, argostranslate, openai SDK (for NVIDIA API), SQLite (stdlib `sqlite3`, WAL).
- **Layout:**
    - `app/main.py` — app factory, lifespan (logging, DB init, background model warmup), CORS, error handlers, router wiring.
    - `app/core/` — `config.py` (`Settings`, pydantic-settings; reads `.env` + OS env; `NVIDIA_API_KEY` never leaves backend), `errors.py` (`AppError` hierarchy → `{error:{code,message,details}}` envelope), `languages.py` (code normalization, `fil`→`tl` alias), `logging_config.py`.
    - `app/api/` — `routes.py` (meta: `/health`, `/ready`, `/providers`, `/languages`), `ws_transcribe.py` (WS endpoint), `sessions.py` (sessions, context, transcripts), `learning.py` (concepts, visualizations, questions, AAC, assistant, transcribe file/text test paths).
    - `app/services/transcription/` — `engine.py` (lazy `TranscriptionService`: file + window transcription, thread locks, state tracking) and `stream.py` (`LiveTranscriptionSession`: PCM16 buffering, watermark/overlap windows, partial/final emission, pause/resume, translation worker queue, concept hookups).
    - `app/services/translation/` — `provider.py` (`TranslationProvider` ABC; `ArgosTranslationProvider` offline default + warmup; `NvidiaLlmTranslationProvider` cloud; installed-pair scanning without heavy import), `manager.py` (async translate with timeout, LRU cache, never raises), `cache.py`.
    - `app/services/concepts/` — `dictionary.py` (8 bilingual concepts, EN+TL keywords) and `detector.py` (hysteresis state machine + throttled optional NVIDIA classifier).
    - `app/services/visualization/registry.py` — 5 typed visualization definitions (params/elements/terminology, EN+TL), strict validation + LLM-safe coercion.
    - `app/services/communication/` — `questions.py` (concept×intent deterministic templates EN/FIL + optional LLM augmentation) and `aac.py` (categorized vocabulary builder).
    - `app/services/context/store.py` — bounded rolling lecture context singleton (60 segments; LLM prompts use last 12 / ≤4000 chars).
    - `app/services/assistant/service.py` — system prompt, untrusted-content wrapping, chat + SSE streaming.
    - `app/services/language/detection.py` — Whisper language codes + deterministic marker-word heuristic.
    - `app/models/` — `events.py` (WS contract models), `schemas.py` (REST contract models); camelCase aliases throughout.
    - `app/storage/` — `database.py` (SQLite WAL schema) + `repository.py` (lectures, transcript_segments, concepts, questions, visualizations). **No raw audio stored.**
- **No Docker, Redis, PostgreSQL, CUDA.** Single-process uvicorn; one Whisper model at a time (transcription serialized by a threading lock).

## 4. Technology selection rationale (verified in Phase 1)

### Transcription — faster-whisper (SYSTRAN/faster-whisper)

- CTranslate2 backend; CPU INT8 quantization; `pip install faster-whisper` (no compiler needed).
- Model sizes (disk / approx. runtime RAM): tiny 75 MiB / ~273 MB; base 142 MiB / ~388 MB; small 466 MiB / ~852 MB. **Selected: base primary, tiny fallback** (benchmark recorded in docs/TESTING.md). Medium+ forbidden without approval.
- Supports 100 languages incl. **Tagalog (`tl`)** and English; `vad_filter` provides Silero VAD (lightweight, ONNX via onnxruntime already a dependency).
- **Limitation:** `task="translate"` only translates into English. Not used for target languages.
- Alternatives considered: whisper.cpp (needs C++ build; fallback only), sherpa-onnx (no Filipino streaming model), WhisperLiveKit (good reference: FastAPI+WS server, VAD segmentation, OpenAI-compatible API — documented as reference; too heavy for Phase 1: torch extras, RAM overhead), collabora/WhisperLive (superseded).

### Translation — replaceable provider (Argos local + NVIDIA API)

- **Argos Translate (argosopentech/argos-translate):** verified en→tl (66 MB) and tl→en (68 MB) OPUS-MT packages exist on the Argos package index; offline, CPU-only, tiny. OPUS-MT benchmark quality: tl→en BLEU 35.0, en→tl BLEU 26.6. One pair per model; no Taglish handling. **Default local provider.**
- **NVIDIA API (integrate.api.nvidia.com/v1, OpenAI-compatible):** general LLMs for Taglish-aware translation and any-language pairs; also used for question generation, explanations, concept classification. Note: NVIDIA NIM `riva-translate-4b-instruct-v2` was evaluated and **excludes Filipino** — not used.
- Alternatives considered: SeamlessM4T (heavyweight, excluded by policy), LibreTranslate (same Argos models, extra server layer — unnecessary), HF opus-mt transformers (heavier runtime).

### LLM — NVIDIA API only

- `NVIDIA_API_KEY` verified present (user + process env). No local LLM downloads (Ollama manifests on disk are incomplete; server not running). Policy: question composition, educational explanations, advanced concept classification via API.

### Visualization — JSXGraph + math.js + SVG/Canvas

- **JSXGraph** (MIT-or-LGPL dual; use MIT): interactive geometry/function plotting with draggable objects → ideal for selectable components with metadata. MIT license confirmed via npm.
- **math.js** (Apache-2.0): expression parsing/evaluation for the math-functions visualizer and on-page calculations.
- matter-js (MIT) deferred — manual kinematics animation suffices for Newton's laws. 3Dmol.js (BSD, citation requested) deferred to molecular-structures extension. PhET (phetsims): reference only — no per-component metadata API for the Visual Question Builder.

### TTS / AAC — browser Web Speech API + custom grid

- Browser `speechSynthesis` for Phase 1 (zero-install). Windows exposes en-US voices only (David, Zira) — **no Filipino voice**; Filipino questions are displayed as text, with English-voice read-aloud as fallback.
- Piper1-gpl (GPL-3.0, local neural TTS) documented as offline fallback; not integrated.
- AAC: lightweight custom communication grid in frontend. cboard (React, symbol boards, 50+ languages) and AsTeRICS Grid used as **reference implementations only** — full platforms too heavy to import.

## 5. Streaming pipeline design (implemented in Phase 2)

1. Frontend captures mic via AudioWorklet → PCM16 LE mono frames (declared `sampleRateHz`; 16 kHz native, others linearly resampled) → binary WebSocket frames (~250 ms each).
2. `LiveTranscriptionSession` buffers PCM in memory with a finalized **watermark** (seconds). Every 0.25 s tick, when ≥0.4 s of new audio has accumulated, it transcribes the window `[watermark − 1.5 s overlap, buffer end]` through faster-whisper (`vad_filter=True`, `condition_on_previous_text=False`, greedy beam). Silero VAD runs inside faster-whisper; per-segment language detection when source is `auto`.
3. Whisper segments whose end is ≥0.75 s before the window end and past the watermark become **finals** (`transcript.final`, emitted immediately with `translationStatus: pending`); the rest stream as deduplicated `transcript.partial` previews. The watermark advances; the buffer is trimmed at 300 s.
4. Translation is **asynchronous**: a bounded worker queue (max 32, concurrency 2, LRU cache) translates finals via the configured provider in a thread with timeout → `translation.final` / `translation.failed` keyed by `transcriptId`. Captions never wait for translation. Source == target → `skipped`.
5. On each final, deterministic bilingual concept matching runs (throttled, hysteresis-guarded); an active-concept change emits `concept.detected`. The optional NVIDIA classifier fires only when the dictionary found nothing (30 s cooldown, ≥10 tokens).
6. Every final is persisted to SQLite and appended to the bounded rolling lecture context (60 segments; LLM prompts consume the last 12 / ≤4000 chars).
7. Frontend maps `concept.detected.visualizationId` → catalog suggestion; student selects element + intent → `POST /api/questions` (deterministic templates first, LLM augmentation for custom/keywords) → editable → student **approves** → `POST /api/sessions/{id}/questions` → TTS/display. Nothing is ever sent automatically.

## 6. Internet dependency map

| Operation | Internet? |
| --- | --- |
| Whisper transcription (base/tiny) | No (models cached in `models/` after first download) |
| Argos en↔tl translation | No (packages cached after first install) |
| NVIDIA translation / questions / assistant / concept classification | Yes |
| gTTS sample generation (scripts only) | Yes |
| npm/pip installs, model first download | Yes |

## 7. Phase boundaries

- **Phase 1 (complete):** scaffold, selected/verified technologies, contracts, smoke tests.
- **Phase 2 (complete):** full backend — WS streaming pipeline (FR-1…FR-4), translation pipeline with caching, concept detection, visualization registry + validation, Visual Question Builder, AAC vocabulary, lesson-aware assistant (chat + SSE), SQLite persistence, session/history/export/summarize endpoints, file/text test paths. 94/94 tests (see TESTING.md).
- **Phase 3 (Codex):** frontend — mic capture + WS client, caption UI, five visualizers rendered from the registry (browser-side math/rendering), question builder + AAC grid + TTS wiring, lesson history UI. No backend changes expected.
- **Phase 4+ (optional):** logic-gates/wave-interference/molecular-structures visualizations, additional Argos language pairs, concept detection tuning.
