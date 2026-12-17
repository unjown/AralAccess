# ARCHITECTURE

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

## 3. Backend architecture

- **Stack:** Python 3.11.9 venv, FastAPI, WebSocket, Pydantic v2, faster-whisper, argostranslate, openai SDK (for NVIDIA API).
- **Layout:**
    - `app/api/routes.py` — `/health` + `/ws/transcribe` skeleton (Phase 1).
    - `app/core/config.py` — `Settings` (pydantic-settings; reads `.env` and OS env; `NVIDIA_API_KEY` never leaves backend).
    - `app/services/transcription/engine.py` — lazy `TranscriptionService` wrapping faster-whisper (CPU, INT8, `vad_filter=True`, models under `models/`).
    - `app/services/translation/provider.py` — `TranslationProvider` ABC with `ArgosTranslationProvider` (offline default) and `NvidiaLlmTranslationProvider` (internet, Taglish-aware). Swappable via `TRANSLATION_PROVIDER`.
    - `app/services/{context,concepts,communication,visualization,assistant}` — Phase 2 placeholders (docstring-only `__init__.py`).
    - `app/models/events.py` — Pydantic contract models; wire format uses camelCase aliases.
    - `app/storage/` — SQLite when persistence is needed (Phase 2+).
- **No Docker, Redis, PostgreSQL, CUDA.** Single-process uvicorn.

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

## 5. Streaming pipeline design (Phase 2 target)

1. Frontend captures mic via AudioWorklet → PCM16 LE mono 16 kHz frames (~250 ms each) → binary WebSocket frames.
2. Backend buffers frames; VAD (Silero) detects speech start/stop → emits `vad.speech_start` / `vad.speech_end`.
3. On speech end (or pause), faster-whisper transcribes the segment → `transcript.partial` during decoding, `transcript.final` at segment end.
4. Translation provider translates final segments (source→target) → `translatedText` attached to final events.
5. Concepts service runs deterministic keyword matching over accumulated lecture context; optional NVIDIA classification for ambiguous cases.
6. Frontend maps concepts → visualization catalog suggestions; student selects element → question generation via NVIDIA API → editable → TTS/display.

## 6. Internet dependency map

| Operation | Internet? |
| --- | --- |
| Whisper transcription (base/tiny) | No (models cached in `models/` after first download) |
| Argos en↔tl translation | No (packages cached after first install) |
| NVIDIA translation / questions / assistant / concept classification | Yes |
| gTTS sample generation (scripts only) | Yes |
| npm/pip installs, model first download | Yes |

## 7. Phase boundaries

- **Phase 1 (complete):** scaffold, selected/verified technologies, contracts, smoke tests. No full pipeline, no visualizers.
- **Phase 2:** WS streaming pipeline (FR-1…FR-4), five initial visualizers with selectable elements, question builder, communication grid, TTS wiring.
- **Phase 3+:** concept detection tuning, transcript history, assistant polish, optional extensions.