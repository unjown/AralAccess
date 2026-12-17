# PROGRESS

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
- **Live mic test**: requires a human speaker — manual procedure documented in TESTING.md §3.1.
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