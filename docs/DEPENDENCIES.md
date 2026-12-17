# DEPENDENCIES

Phase 3 note (2026-12-17): the frontend currently uses React, TypeScript, Vite and Tailwind. JSXGraph and math.js remain installed but are not used by the current visualizers; diagrams are SVG. No new models were downloaded.

Phase 1 verified dependency set, extended in Phase 2 (python-multipart). Install commands at the bottom. Nothing here requires Docker, CUDA, Redis or PostgreSQL. No new heavy dependencies were added in Phase 2 — the backend runs on the existing stack plus the Python standard library (sqlite3, asyncio, threading).

## 1. Backend (Python 3.11.9, `backend\.venv`)

### Direct dependencies (`backend/requirements.txt`, pinned)

| Package | Version | Purpose | License |
| --- | --- | --- | --- |
| fastapi | 0.168.1 | HTTP + WebSocket framework | MIT |
| uvicorn[standard] | 0.58.0 | ASGI server (websockets, httptools included) | BSD-3-Clause |
| pydantic | 2.14.4 | Contract models / validation | MIT |
| pydantic-settings | 2.16.4 | `.env` + OS env configuration | MIT |
| faster-whisper | 1.2.1 | Speech recognition (CTranslate2, CPU INT8) | MIT |
| argostranslate | 1.11.0 | Offline local translation (OPUS-MT) | Package metadata undeclared; upstream repo `argosopentech/argos-translate` is MIT |
| openai | 3.72.0 | NVIDIA API client (OpenAI-compatible) | Apache-2.0 |
| python-dotenv | 1.2.4 | Env file loading | BSD-3-Clause |
| psutil | 7.2.2 | RAM/latency measurement in smoke scripts | BSD-3-Clause |
| gtts | 2.5.4 | Filipino sample generation (scripts only) | MIT |
| httpx | 0.29.0 | TestClient / HTTP | BSD-3-Clause |
| python-multipart | 0.0.34 | Multipart form parsing for `POST /api/transcribe/file` (Phase 2) | MIT |
| pytest | 9.2.0 | Backend tests | MIT |
| xx-sent-ud-sm | 3.8.0 | Spacy multilingual sentencizer required by the Argos SPACY chunk path | MIT (spacy model package) |

### Notable transitive dependencies (auto-installed)

| Package | Version | Notes |
| --- | --- | --- |
| ctranslate2 | 4.9.3 | faster-whisper + argos inference backend; CPU INT8 |
| av (PyAV) | 18.1.1 | Audio decoding — **replaces system FFmpeg** (not installed) |
| onnxruntime | 1.32.0 | Runs faster-whisper's Silero VAD (`vad_filter`) |
| numpy / tokenizers / huggingface-hub | 2.4.6 / 0.23.3 / 1.16.1 | Model loading and tokenization |
| torch / spacy / stanza | 2.15.0 / 3.8.14 / 1.10.1 | Pulled by argostranslate 1.11. **Disk-only in our path** (translate uses CTranslate2 + spacy sentencizer); stanza is installed but unused after the SPACY-chunk fix. Import cost measured: ~6.7 s / ~294 MB RSS when `argostranslate.translate` is imported — warm up lazily, not at startup. |

## 2. Frontend (`frontend/package.json`)

| Package | Version | Purpose | License |
| --- | --- | --- | --- |
| react / react-dom | 19.3.1 | UI | MIT |
| typescript | (template) | Language | Apache-2.0 |
| vite / @vitejs/plugin-react | 8.4.4 / (template) | Build + dev server | MIT |
| tailwindcss / @tailwindcss/vite | 4.3.5 | Styling | MIT |
| zustand | 5.1.0 | Shared state | MIT |
| jsxgraph | 1.14.4 | Interactive scientific visualization | **(MIT OR LGPL-3.0-or-later) — we use MIT** |
| mathjs | 15.3.0 | Math expression parsing/evaluation | Apache-2.0 (attribution: see mathjs NOTICE) |
| oxlint | (template, dev) | Linting | MIT |

shadcn/ui intentionally deferred (not needed for the Phase 1 scaffold; add in Phase 2 if component needs justify it).

## 3. AI model download policy record

Policy: record name, size, runtime memory, languages, purpose, hardware compatibility **before** downloading; smallest suitable model; no unnecessary alternatives. All sizes below are **measured on disk** after download.

| Model | Download size | Runtime RAM (measured peak) | Languages | Purpose | Hardware compatibility |
| --- | --- | --- | --- | --- | --- |
| `Systran/faster-whisper-tiny` | 78.2 MB | 257–272 MB | 100 incl. `tl`, `en` | Fallback / low-RAM transcription | ✓ CPU INT8 (RTF 0.15–0.22) |
| `Systran/faster-whisper-base` | 147.9 MB | 358–374 MB | 100 incl. `tl`, `en` | **Primary transcription** | ✓ CPU INT8 (RTF 0.22–0.31) |
| Argos `en→tl` package | 69.3 MB | shared argos runtime (~294 MB import RSS) | en→tl | Offline translation | ✓ CPU CTranslate2 |
| Argos `tl→en` package | 71.5 MB | shared argos runtime | tl→en | Offline translation | ✓ CPU CTranslate2 |
| `xx_sent_ud_sm` (spacy) | 4.3 MB | negligible | multilingual SBD | Argos sentence splitting (SPACY chunk path) | ✓ CPU |
| NVIDIA API models | 0 (remote) | 0 local | see §4 | Translation (alt), questions, assistant | ✓ API only |

**Not downloaded (policy):** Whisper small/medium/large/turbo (base sufficient; medium+ needs approval), SeamlessM4T (heavyweight, excluded), local LLMs incl. Qwen (NVIDIA API used instead; Ollama on disk has incomplete manifests only), NVIDIA `riva-translate-4b-instruct-v2` (verified: **no Filipino support**). Pre-existing on machine (not ours): `BAAI/bge-small-en-v1.5` in HF cache.

Whisper models live in `models/` (gitignored) via `download_root`. Argos packages install to the Argos data dir.

## 4. NVIDIA API endpoint facts (verified 2026-12-17)

- Base URL: `https://integrate.api.nvidia.com/v1` (OpenAI-compatible). Key: `NVIDIA_API_KEY` (set at user level; never committed, never sent to frontend).
- 33 models visible to the key; `models.list()` takes ~12 s (cache it in Phase 2 if needed).
- **Selected: `nvidia/nemotron-3.5-bolt-e4b`** — all translation prompts correct; cold call ~13 s, warm 0.46–0.69 s.
- Alternate verified: `qwen/qwen4-35b-a3b` (same results, warm ~0.6 s).
- Rejected after testing: `meta/llama-3.1-8b-instruct` (410 — delisted), `google/gemma-3-4b-it` (404 on chat despite listing), `z-ai/glm-5.3-flash` (empty content on 2/3 prompts — reasoning-token behavior), `riva-translate-4b-instruct-v2` (no Filipino).

## 5. Internet requirement map

| Operation | Internet |
| --- | --- |
| Whisper transcription (after first download) | No |
| Argos en↔tl translation (after first install) | No |
| NVIDIA translation / questions / assistant | Yes |
| First model/package downloads (HF, Argos index, spacy model) | Yes |
| gTTS sample generation (scripts only) | Yes |
| npm / pip installs | Yes |

## 6. Install commands (reproduce)

```bat
:: Backend (from project root)
py -3.11 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

:: Frontend
cd frontend
npm install
```

Model downloads happen lazily: `scripts\transcribe_sample.py` (Whisper → `models\`), `scripts\install_argos_models.py` (Argos en↔tl), spacy sentencizer auto-fetches `xx_sent_ud_sm` on first SPACY-chunk translation.

## 7. Reference-only projects (not dependencies)

- **WhisperLiveKit** (`QuentinFuxa/WhisperLiveKit`) — streaming server design reference (VAD segmentation, WS protocol). Not installed (torch extras, RAM overhead).
- **cboard** (`cboard-org/cboard`), **AsTeRICS Grid** (`asterics/Asterics-Grid`) — AAC UX references for the communication grid. Not installed.
- **piper1-gpl** (`OHF-Voice/piper1-gpl`, GPL-3.0) — offline TTS fallback option. Not installed (GPL; browser TTS used first).
- **PhET** (`phetsims`), **matter-js**, **3Dmol.js** — deferred visual references; no component metadata API (PhET) or need (matter-js/3Dmol.js) in Phase 1.

FFmpeg: **not installed** (system-wide installs avoided). PyAV (`av` 18.1.1) decodes WAV/MP3/OGG in-process. Optional later: `winget install Gyan.FFmpeg`.
