# AGENTS.md

Guidance for AI coding agents working on AralAccess.

## Project

AralAccess is an accessible classroom companion for deaf, hard-of-hearing, non-speaking and language-barrier students. Flagship feature: Live Visual Communication (LVC) — live captions, translation, concept detection, interactive scientific visualizations, and student question generation. Priority languages: Filipino, English, Taglish.

Read before implementing:

- `docs/REQUIREMENTS.md` — what the app must do
- `docs/ARCHITECTURE.md` — selected technologies and rationale
- `docs/CONTRACTS.md` — frontend/backend wire protocol
- `docs/DEPENDENCIES.md` — installed packages, models, licenses, download policy
- `docs/PROGRESS.md` — current state, decisions, blockers
- `docs/TESTING.md` — how to run and record tests

## Permanent coding rules

- Use modular, focused implementation.
- Use camelCase for variables, functions, methods and object properties where language conventions permit.
- Use PascalCase for classes, interfaces and types.
- Use UPPER_SNAKE_CASE for global constants where appropriate.
- Use same-line opening braces in brace-based languages.
- Use four-space indentation.
- Use semicolons in JavaScript and TypeScript.
- Preserve working functionality and public interfaces.
- Avoid unnecessary comments, abstractions and blank lines.
- Fix root causes rather than adding temporary patches.
- Do not fabricate AI responses, benchmark results or test results.
- Clearly distinguish development fixtures from production functionality.
- Never expose API keys to the frontend.
- Do not train new AI models.
- Prioritize existing open-source technology.
- Read project documentation before implementation.
- Update PROGRESS.md and TESTING.md before ending each phase.

Language notes: Python follows PEP 8 (snake_case functions/variables, PascalCase classes); JS/TS follow the camelCase/PascalCase rules above.

## Environment

- Windows. CMD-compatible commands by default; identify PowerShell commands when necessary.
- Backend venv: `backend\.venv` (Python 3.11.9). Activate with `backend\.venv\Scripts\activate`.
- Backend runs from `backend\`: `uvicorn app.main:app --port 8000`. Tests: `python -m pytest`.
- Frontend: `cd frontend`, then `npm run dev` or `npm run build`.
- Smoke-test scripts live in `scripts\` (see `docs/TESTING.md`).
- Whisper models download to `models\` (gitignored). `NVIDIA_API_KEY` comes from the environment or `.env` — never commit it, never expose it to the frontend.

## Hardware constraints

AMD Ryzen 3 5300U (4 cores / 8 threads), ~6 GB usable RAM, integrated AMD Radeon graphics, no CUDA GPU (Vulkan previously verified). CPU-only INT8 inference only. Keep models small (Whisper tiny/base). Do not download Whisper Medium/Large or local LLMs without explicit approval. See `docs/DEPENDENCIES.md` for the model download policy and recorded sizes.