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

**Phase 1 complete** — environment inspected, technologies selected and verified, project scaffolded, contracts documented, smoke tests executed and recorded. See [docs/PROGRESS.md](docs/PROGRESS.md) and [docs/TESTING.md](docs/TESTING.md).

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

Health check: `curl http://127.0.0.1:8000/health`. Tests: `python -m pytest`.

Copy `.env.example` to `.env` and set `NVIDIA_API_KEY` for LLM/NVIDIA-translation features.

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
    frontend/          React + TS + Vite app (features: listen, speak, visualize, ask, lessons)
    backend/
        app/
            api/       HTTP + WebSocket routes
            core/      settings/config
            services/  transcription, translation, context*, concepts*, communication*, visualization*, assistant*
            models/    Pydantic contract models
            storage/   persistence (* Phase 2 placeholders)
        tests/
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