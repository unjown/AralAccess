# AralAccess

An accessible classroom companion for deaf, hard-of-hearing, non-speaking and language-barrier students.

Flagship feature — **Live Visual Communication (LVC)**:

1. Capture the teacher's speech
2. Generate live captions in the original language
3. Translate captions into the student's selected language (priority: Filipino, English, Taglish)
4. Detect educational concepts from the lecture
5. Suggest relevant interactive scientific visualizations
6. Let the student select components within the visualization
7. Generate editable questions from the selected component and communication intent
8. Speak or display the student-approved question

## Status

**Phase 2 complete** — the full functional backend is implemented and tested: live WebSocket speech recognition (faster-whisper), async live translation (Argos local / NVIDIA cloud), shared lecture context, bilingual concept detection, visualization registry with validation, Visual Question Builder, AAC vocabulary, lesson-aware assistant (chat + SSE streaming), SQLite persistence, session/history/export endpoints, and development text/file transcription paths. **94/94 tests pass** (90 unit + 4 real-model integration) plus real-server verification. See [docs/PROGRESS.md](docs/PROGRESS.md), [docs/TESTING.md](docs/TESTING.md) and the wire contracts in [docs/CONTRACTS.md](docs/CONTRACTS.md).

**Phase 3 (frontend) is next** — the backend is stable; no backend changes are expected. The Phase 3 handoff for Codex is at the top of [docs/PROGRESS.md](docs/PROGRESS.md).

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, Zustand, JSXGraph, math.js, SVG/Canvas |
| Backend | Python 3.11, FastAPI, WebSocket, Pydantic |
| Speech recognition | faster-whisper (CTranslate2, CPU INT8), Whisper `base`/`tiny`, Silero VAD via faster-whisper `vad_filter` |
| Translation (local) | Argos Translate (OPUS-MT en↔tl packages, offline) |
| Translation (alt) + LLM | NVIDIA API (OpenAI-compatible) for Taglish-aware translation, question generation, concept classification |
| TTS | Browser Web Speech API (speechSynthesis); Piper1-gpl documented as offline fallback |

No Docker, Redis, PostgreSQL, CUDA or local LLM downloads. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md).

## Quick start

### Backend

```bat
cd backend
.venv\Scripts\activate
uvicorn app.main:app --port 8000
```

Health check: `curl http://127.0.0.1:8000/health`; readiness (wait for this before using the live pipeline): `curl http://127.0.0.1:8000/ready`. Interactive API docs: `http://127.0.0.1:8000/docs`.

Tests: `python -m pytest` (94 tests), `python -m pytest -m "not integration"` (unit only, no network), `python -m pytest -m integration` (real models).

Copy `.env.example` to `.env` and set `NVIDIA_API_KEY` for LLM features (assistant, LLM question augmentation, cloud translation). The backend is fully functional offline without it (Argos local translation, template questions, deterministic concepts).

### Frontend

```bat
cd frontend
npm install
npm run dev
```

### Smoke tests

See [docs/TESTING.md](docs/TESTING.md) for exact commands (sample generation, transcription, translation, NVIDIA API, server startup).

## Project structure

```
AralAccess/
    frontend/          React + TS + Vite app (features: listen, speak, visualize, ask, lessons) — Phase 3
    backend/
        app/
            api/       routes (meta), ws_transcribe, sessions, learning
            core/      config, errors, languages, logging
            services/  transcription (engine + live stream), translation (providers + manager + cache),
                       concepts (dictionary + detector), visualization (registry),
                       communication (questions + AAC), context (rolling store), assistant, language
            models/    events (WS) + schemas (REST) contract models
            storage/   SQLite database + repository
        tests/         94 tests (unit + integration)
    models/            downloaded AI models (gitignored)
    scripts/           smoke-test and utility scripts
    docs/              requirements, architecture, contracts, dependencies, progress, testing
```

## Documentation

- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/CONTRACTS.md](docs/CONTRACTS.md)
- [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md)
- [docs/PROGRESS.md](docs/PROGRESS.md)
- [docs/TESTING.md](docs/TESTING.md)
- [AGENTS.md](AGENTS.md) — permanent coding rules for AI agents

## Hardware notes

Development machine: AMD Ryzen 3 5300U, 8 GB RAM (~6 GB usable), integrated graphics, no CUDA. All inference is CPU-only INT8. Translation runs offline via Argos; the NVIDIA API provides higher-quality and Taglish-aware translation when internet is available.