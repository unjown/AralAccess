# PROGRESS

## Frontend density refinement — 2026-12-17

- Replaced the separate brand/settings row and navigation row with one shared 68px desktop header. Brand, five text navigation links and Settings now share the row; the active destination uses a restrained underline. Mobile retains the compact header and bottom navigation.
- Removed redundant oversized page headings from Listen, Speak, Visualize, Ask and Lessons. Listen now places input/language selectors, recording actions and status in one compact toolbar. Its caption and inline visualization workspaces use a 55/45 desktop split and stack on narrower screens.
- Added consistent compact spacing and control sizing for AAC, simulation controls, chat and saved lessons. Existing accessibility settings, adjustable captions, tab-capture guidance and error text remain available. No backend, audio, translation, AI or scientific calculation behavior changed.
- Frontend verification on 2026-12-17: `npm run build` passed (TypeScript clean; Vite emitted the existing >500 kB Newton 3D chunk warning); `npm run lint` passed with no output. The in-app browser host was unavailable, so rendered desktop/mobile viewport inspection and interaction checks were not completed. Responsive CSS was reviewed in source; this does not substitute for browser testing.

## Inline visualization upgrade — 2026-12-17

- Listen now renders a supported, confident concept beside captions automatically, with pin and expand controls. The same visualizer and scene state are shared with Visualize. Finalized lecture text supplies validated values; student adjustments take precedence.
- Added lazy Three.js Newton model with orbit controls and SVG fallback. The other four scenes remain SVG. Raw ASR and optional context-refined captions are stored separately.
- Backend suite: 100 passed. Frontend build/lint passed. Nine calculation and scene extraction tests passed. Two recorded-audio WebSocket runs after the detector reset each received three paired translations and an Ohm's law concept event. Browser layout, WebGL fallback, and full inline question flow were not automated in this turn; the user reports browser tab audio works.

## Classroom integration refinement — 2026-12-17

- Reworked Listen as a compact caption workspace with paired original/translated segments, timestamps, source selection, recording controls and a concept panel. Manual text and file upload appear only when chosen.
- Added user-authorized browser tab audio through `getDisplayMedia`. The app verifies an audio track and streams mono PCM16 to the existing WebSocket. The video track is retained only for the browser sharing lifecycle; it is never rendered, recorded or transmitted by AralAccess. Pause, stop, ended sharing and disconnect clean up media resources.
- Reorganized Speak into stable AAC groups, a message composer, explicit approval actions, a large-text display and recent-message list. Ask now uses the existing SSE assistant endpoint with cancel/retry and transcript references. Lessons has search, structured transcripts, export and confirmed delete. Visualize uses a simulation-first desktop/mobile layout.
- Added a conservative scientific glossary after local Argos translation. Eight actual source/Argos/refined examples are in `SCIENTIFIC_TRANSLATION_EXAMPLES.json`; this improves the tested electrical, projectile, function and sorting wording without changing original captions. It is not a general translation quality guarantee.
- Verification in this turn: backend **98 passed** in 61.17 s; frontend build and lint passed; four visualizer regression tests passed. The prior recorded-audio WebSocket benchmark received three finalized captions and three completed translations with matching segment ids (see TESTING.md).
- Browser tab automation was unavailable (`browser access host is unavailable`); automatic approval review also rejected switching from the current signed-in Oracle Cloud page to the existing AralAccess tab because the target was considered uncertain. No cloud action was taken. Tab capture, physical microphone use, visual layout, text-to-speech and the YouTube flagship scenario remain manual acceptance tests.

## Phase 3 checkpoint — 2026-12-17

- Implemented a connected React shell with five destinations, mobile navigation, themes, text sizing and caption controls.
- Wired backend language/catalog discovery, WebSocket PCM microphone capture, live captions, translation updates, concept suggestions, text/file fallback, question suggestions with explicit approval, AAC vocabulary, assistant chat, and saved lesson browsing/export/deletion.
- Added initial SVG representations for five required visualization entries. Ohm, projectile and Newton values calculate locally; mathematical functions and sorting are still static diagrams and do not meet the required interaction contract. The visualization parameter control currently needs enum handling and stronger validation.
- Backend startup and /ready succeeded with Whisper base, SQLite and Argos ready. /languages returned en/tl targets. No backend code was changed.
- Verification: 90 unit tests passed; full suite 93 passed, one real WebSocket/Argos translation integration test failed. Frontend build passed. Frontend lint reported hook warnings. Classroom microphone, mobile accessibility, latency and resource measurements were not performed.
- Phase 3 is incomplete. See KNOWN_LIMITATIONS.md and DEMO_GUIDE.md.

## Phase 2 — Backend Implementation and Integration — COMPLETE (2026-12-17)

### Completed tasks

1. **FastAPI backend foundation:** config management (extended `Settings` with ~25 Phase 2 fields, `.env` + OS env), structured error envelope (`{error:{code,message,details}}` via `AppError` hierarchy + FastAPI handlers), logging setup, CORS (frontend dev origin), request limits (upload cap, body limits, WS buffer bound), graceful shutdown (warmup task cancel, translation drain), health `/health` + readiness `/ready` (503 while models load) + `/providers` + `/languages`.
2. **Live speech recognition** (`/ws/transcribe`): PCM16 ingestion with odd-byte carry and linear resampling for non-16 kHz rates; watermark/overlap-window transcription on faster-whisper base (INT8, `vad_filter`, `condition_on_previous_text=False`, greedy beam); `transcript.partial` (deduped) + `transcript.final` events; start/pause/resume/stop controls with tail flush; per-tick error recovery (`internal_error`, session continues); model-load failure → `model_unavailable` + close 1011; bounded buffer with trim; resource cleanup on disconnect; global serialization of model calls (single model, thread lock shared with REST path).
3. **Live translation:** replaceable provider interface (`TranslationProvider` ABC) — local **Argos** (en↔tl OPUS-MT, offline; installed pairs discovered by scanning package metadata, no heavy import) and cloud **NVIDIA LLM** (Taglish-aware); async `TranslationManager` (bounded queue 32, concurrency 2, LRU cache 1024, per-call timeout) emitting `translation.final` / `translation.failed` keyed by `transcriptId`; captions never block on translation; `providerType: local|cloud` always reported; no silent provider switching; `fil` accepted as `tl` alias.
4. **Shared lecture context engine:** bounded rolling context singleton (60 segments; LLM prompts use last 12 / ≤4000 chars); stores lecture id, original + translated segments, subject, recent concepts, active concept, terminology, selected element, active visualization, recent questions; SQLite persistence (WAL; lectures, transcript_segments, concepts, questions, visualizations); **no raw audio stored**; session reset/deletion; `GET /api/context` + `POST /api/context/reset`.
5. **Concept detection:** deterministic bilingual dictionary (8 concepts: Ohm's law, projectile motion, Newton's laws, math functions, sorting + optional logic gates, wave interference, molecular structures; EN + FIL/Taglish loanword keywords); confidence + matched-keyword evidence; hysteresis state machine prevents visualization flapping (replace only on +0.15 confidence or 60 s staleness); `concept.detected` WS events; optional NVIDIA classifier only when dictionary empty (30 s cooldown, ≥10 tokens, JSON-validated).
6. **Visualization configuration engine:** typed registry — 5 visualizations with unique ids, concepts, subjects, engines, typed params (ranges/defaults/units/EN+TL labels), selectable elements (bilingual labels/descriptions, element types, metadata), supported intents, EN/TL terminology; strict validation (422 with per-field details) + LLM-safe coercion (clamp/drop) that never accepts code or expressions; `GET /api/visualizations` + `POST /api/visualizations/config`.
7. **Visual Question Builder:** `POST /api/questions` — 9 canonical intents (+ legacy aliases clarify/relate/check), deterministic concept×intent templates in EN and FIL (Taglish keeps scientific terms English) as fast offline fallback, LLM augmentation for custom/keywords/unsupported concepts (strict JSON ≤3 questions, validated, template fallback on failure); ≤3 editable suggestions with `source: template|llm|hybrid`; nothing auto-sent or auto-spoken; approved questions persisted via `POST /api/sessions/{id}/questions`.
8. **Context-aware AAC:** `GET /api/aac/vocabulary` — categorized records (basic, question words, comprehension, + lesson-enriched concept/terminology/component records from the active context) with stable ids, EN+TL labels, icon ids, keyword filtering.
9. **Lesson-aware assistant:** `POST /api/assistant/chat` + `POST /api/assistant/stream` (SSE delta/done/error); server-side system prompt; transcripts and lesson text wrapped as untrusted data (prompt-injection hardened); deterministic segment references; bounded context; timeouts; cancellation on client disconnect; 503 without API key.
10. **History and lessons:** session CRUD, transcripts feed with cursor pagination, export (JSON/TXT), LLM lesson summaries, saved questions and visualization configs, session reset/delete.
11. **Dev/demo test paths:** `POST /api/transcribe/file` (multipart, size-capped) and `POST /api/transcribe/text` — both explicitly marked `mode: file_upload|text_input` + note "not live microphone input".
12. **Tests:** 94/94 passing — 90 unit (mocked engine/provider, no network) + 4 integration (real Whisper on recorded sample via live WS, real Argos en→tl, real NVIDIA questions). Full evidence in TESTING.md.
13. **Real-server verification:** uvicorn startup on :8123 — `/health` 200, `/ready` ready (whisper base loaded 2.3 s, argos warmed), `/providers`, `/languages` (101 sources, targets tl/en), `/api/visualizations` (5), `/api/transcribe/text` end-to-end (auto-detect en → real Argos tl translation → ohms_law concept), `/api/questions` (template TL output). Warmup logs captured.
14. **Docs updated:** README.md, ARCHITECTURE.md, CONTRACTS.md (full Phase 2 rewrite), DEPENDENCIES.md (+python-multipart), PROGRESS.md, TESTING.md.

### Test results summary

**94 passed** (90 unit + 4 integration) in ~56 s; live-server smoke checks all passed. Details, commands and measured latencies in TESTING.md §5–6.

### Known limitations (explicit, carried from Phase 1 + new)

- Whisper base mishears "Ohm's law" in TTS sample audio as "OMSLA"/"omes law" (documented quirk; concept dictionary still matches via voltage/current/resistance keywords). Live human speech performance untested (needs a human — TESTING.md §7).
- Argos OPUS-MT context errors persist ("current" → "kasalukuyang panahon"); NVIDIA is the quality path.
- Argos has no Taglish handling (one pair per model, monolingual output); NVIDIA provider covers Taglish.
- Cold Argos first call ~13 s (sentencizer init) — warmup task absorbs it at startup; `TRANSLATION_TIMEOUT_SECONDS` default raised to 15 s.
- `vad.speech_start`/`vad.speech_end` events are defined in the schema but not emitted in Phase 2 (window-based segmentation subsumes them).
- Streaming assistant cancellation discards output but cannot abort the upstream HTTP request mid-flight (documented).
- Filipino TTS voice still unavailable on this machine (browser en-US voices only) — frontend concern, Phase 3.

### Phase 3 handoff (for Codex — frontend)

**Backend is complete and stable. No backend changes are expected for Phase 3.** Integration requirements:

1. **Read `docs/CONTRACTS.md` first** — it is the authoritative wire contract (rewritten for Phase 2). All JSON is camelCase; error envelope `{error:{code,message,details}}`.
2. **Startup order:** poll `GET /ready` until `status: "ready"` (models warm up in background ~10 s after uvicorn start), then open `ws://localhost:8000/ws/transcribe`.
3. **WS flow:** `ready` → send `start {sourceLanguage, targetLanguage, sampleRateHz}` → store `lectureId` from `started` → stream PCM16 binary frames (8000-byte chunks) → render `transcript.partial` as replaceable preview → append `transcript.final.originalText` immediately → update the same caption when `translation.final` arrives (match `transcriptId` == final `id`; handle `translation.failed` by code) → optionally surface `concept.detected` as a visualization suggestion → `pause`/`resume`/`stop` controls.
4. **Languages:** populate selectors from `GET /languages` (sources = auto + 100 Whisper codes; targets = active provider's real pairs). Treat `fil` as `tl`.
5. **Visualizations:** render from `GET /api/visualizations` (params with ranges/defaults/units, bilingual element labels, terminology); configure via `POST /api/visualizations/config` (handle 422 `details` per field). All physics/math computed and drawn in the browser — backend serves config only, never code.
6. **Question builder:** element + intent → `POST /api/questions` → show ≤3 editable suggestions (`questionText` = primary) → student edits/approves → persist with `POST /api/sessions/{id}/questions`. **Never auto-send or auto-speak.** Intents: why, how, what_if, explain, example, repeat, compare, dont_understand, custom.
7. **AAC grid:** `GET /api/aac/vocabulary?language=&conceptId=` — render by category; records are stable and editable.
8. **Assistant:** `POST /api/assistant/chat` or SSE `POST /api/assistant/stream` (events: delta/done/error). Handle 503 `model_unavailable` gracefully (no key configured).
9. **History:** sessions list/detail, transcripts feed (`nextCursor` int pagination), export, summarize, delete/reset.
10. **Test paths:** `POST /api/transcribe/text` and `/api/transcribe/file` for demos without a mic — responses carry `mode` + `note`; display that honestly in the UI.
11. **Watch-outs:** Argos cold start ~13 s (first translation after a fresh server may be slow — the warmup task usually absorbs it); Whisper TTS-sample quirks above; Taglish audio garbles Whisper (NVIDIA translation normalizes text input); one model at a time — do not add parallel transcription requests.
12. **Run backend:** `cd backend && .venv\Scripts\activate && uvicorn app.main:app --port 8000`. Frontend dev server expects CORS origin `http://localhost:5173` (configured default).

## Phase 1 — Setup, Installation and Technology Evaluation — COMPLETE (2026-12-17)

### Completed tasks

1. **Environment inspected:** Python 3.13.7/3.11.9/3.10 + Anaconda 3.9 present (venv uses **3.11.9** for ML wheel compatibility); Node v26.13.1 + npm 11.20.0; Git 2.37.1; FFmpeg **absent** (mitigated by PyAV); Ryzen 3 5300U, ~6 GB usable RAM, no CUDA (Vulkan verified previously); 61.5 GB free disk; `NVIDIA_API_KEY` set (user level); Ollama installed but server down with incomplete model manifests (ignored per policy); Windows TTS = en-US only (David, Zira); Realtek mic path present.
2. **Repository research completed** (all candidates verified against actual READMEs/docs/source, not names): live-translate topic, WhisperLiveKit, WhisperLive, faster-whisper, whisper.cpp, argos-translate, seamless_communication, sherpa-onnx, LibreTranslate, phetsims, jsxgraph, matter-js, mathjs, 3Dmol.js, cboard, AsTeRICS Grid, piper1-gpl. Findings distilled in `docs/ARCHITECTURE.md` §4 and `docs/DEPENDENCIES.md` §7.
3. **Technologies selected** (rationale in ARCHITECTURE.md):
   - Transcription: **faster-whisper 1.2.1** (CTranslate2 CPU INT8), model **base** primary / **tiny** fallback — benchmarked, see TESTING.md §2. VAD via built-in Silero (`vad_filter`).
   - Translation: **replaceable provider** — local **argostranslate 1.11** (en↔tl OPUS-MT, offline) + **NVIDIA API** (`nvidia/nemotron-3.5-bolt-e4b`, Taglish-aware) selectable via `TRANSLATION_PROVIDER`.
   - LLM: **NVIDIA API only** (no local LLM downloads).
   - Visualization: **JSXGraph** (MIT chosen from dual license) + **math.js** + SVG/Canvas; PhET/matter-js/3Dmol.js deferred.
   - TTS: browser speechSynthesis; AAC: custom lightweight grid (cboard/AsTeRICS as references); Piper documented as fallback.
4. **Project scaffolded:** full structure per spec (frontend features dirs, backend api/core/services/models/storage, models/, scripts/, docs/), git repo initialized, `.gitignore` + `.env.example` created.
5. **Dependencies installed:** backend venv (`backend\requirements.txt` pinned), frontend (`zustand`, `jsxgraph`, `mathjs`, `tailwindcss` + `@tailwindcss/vite`).
6. **Documentation written:** AGENTS.md, README.md, docs/{REQUIREMENTS, ARCHITECTURE, CONTRACTS, DEPENDENCIES, PROGRESS, TESTING}.md. Contracts cover all 12 required areas (CONTRACTS.md §1–14).
7. **Smoke tests executed** — 14/14 recorded in TESTING.md §1. Highlights: pytest 2 passed; uvicorn health 200; Vite build 482 ms + dev 200 OK; Whisper base transcribes English perfectly and Tagalog well (RTF 0.22–0.31, RAM ≤ 374 MB); Argos en↔tl translation works offline (warm 0.2–0.6 s); NVIDIA nemotron-3.5-bolt-e4b translates en↔fil + Taglish correctly (warm 0.46–0.69 s).
8. **Root-cause fix applied:** argostranslate 1.11 Stanza sentencizer has no Tagalog processor → `ArgosTranslationProvider` now forces `ChunkType.SPACY` (`xx_sent_ud_sm`, 4.3 MB). MiniSBD path avoided (SSL cert failure on this machine).

### Installation commands used

```bat
py -3.11 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip fastapi "uvicorn[standard]" pydantic pydantic-settings faster-whisper argostranslate openai python-dotenv psutil gtts pytest httpx
npm create vite@latest frontend -- --template react-ts
cd frontend && npm install && npm install zustand jsxgraph mathjs tailwindcss @tailwindcss/vite
```

Model downloads (policy-recorded in DEPENDENCIES.md §3): `Systran/faster-whisper-tiny` 78.2 MB, `Systran/faster-whisper-base` 147.9 MB (lazy, into `models/`), Argos `en→tl` 69.3 MB + `tl→en` 71.5 MB, spacy `xx_sent_ud_sm` 4.3 MB.

### Test results summary

See `docs/TESTING.md` for the full matrix (14 executed tests, all passing or explicitly recorded with errors) and rejected-candidates list. Measured: Whisper base RTF 0.31 (EN) / 0.22 (TL), RAM peak ≤ 374 MB; Argos warm latency 0.2–0.6 s; NVIDIA warm latency 0.46–0.69 s (cold ~13 s).

### Blockers / limitations (explicit)

- **Filipino TTS: BLOCKED on this machine** — Windows exposes en-US voices only; no fil-PH voice in browser speechSynthesis. Fallback: display text + English-voice read-aloud. Piper has no Filipino voice either.
- **Taglish transcription**: Whisper handles one language per segment; code-switched audio (e.g., "Ohm's law" inside Tagalog) is garbled. Mitigation: NVIDIA LLM translation normalizes Taglish input; deterministic per-segment language detection in Phase 2.
- **Argos quality**: OPUS-MT en↔tl has context errors ("current" → "kasalukuyang panahon"). NVIDIA provider is the quality path; Argos is the offline path.
- **Live mic test**: requires a human speaker — manual procedure documented in TESTING.md §7.1.
- **NVIDIA cold start ~13 s** per model per session — Phase 2 should warm up or tolerate it.
- FFmpeg not installed (PyAV covers current needs; optional `winget install Gyan.FFmpeg` later).

### Phase 2 handoff

**Goal:** implement the LVC streaming pipeline (FR-1…FR-9 in REQUIREMENTS.md) per CONTRACTS.md.

1. **Backend WS pipeline** (`/ws/transcribe`): buffer binary PCM16 16 kHz frames → Silero VAD segmentation → `faster-whisper` (base INT8, `vad_filter`) → emit `transcript.partial`/`transcript.final` → translate via provider → attach `translatedText`. Reuse `TranscriptionService` (app/services/transcription/engine.py) and `TranslationProvider` (app/services/translation/provider.py). Warm models at startup in a background task (cold load ~2 s warm-cache; first-run download already done).
2. **Frontend**: mic capture via AudioWorklet (PCM16 16 kHz, 250 ms frames), WS client with reconnect backoff, caption UI (listen feature), language selector (`/api/languages` — implement from Whisper lang list + provider capabilities).
3. **Visualizers** (Phase 2 core): ohms-law, projectile-motion, newtons-laws, math-functions, sorting-algorithms as JSXGraph/SVG/Canvas components exposing `SelectableElement[]` per CONTRACTS.md §9. No physics engine needed.
4. **Question builder** (ask feature): element + intent → `POST /api/questions` (NVIDIA nemotron-3.5-bolt-e4b) → editable → speechSynthesis/display.
5. **Concepts**: deterministic keyword catalog first (offline); optional NVIDIA classification later.
6. **Keep**: one model at a time; browser-side rendering/math; no new heavy dependencies; follow AGENTS.md rules; update PROGRESS.md + TESTING.md each phase.
7. **Watch-outs**: argos import costs ~294 MB RSS / 6.7 s (lazy-init, not at import time of the app); stanza is installed but unused; `xx_sent_ud_sm` must stay pinned; NVIDIA `models.list()` is slow (12 s) — cache if used.
