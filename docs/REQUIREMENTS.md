# REQUIREMENTS

Phase 3 implementation status as of 2026-12-17: application navigation and backend-connected prototype exist, but the full requirements below are not yet met. In particular, mathematical functions and sorting interaction, mobile/browser scenario testing, and visual question workflow verification remain open.

## 1. Product overview

AralAccess is an accessible classroom companion for deaf, hard-of-hearing and non-speaking students, as well as students experiencing language barriers. The flagship feature is **Live Visual Communication (LVC)**.

### Personas

- **Student (deaf/HoH)** — needs live captions in a familiar language, visual explanations, and a way to ask questions without speaking.
- **Student (language barrier)** — needs real-time translation of the lecture into Filipino or another supported language.
- **Teacher** — speaks naturally; no behavior change required beyond normal lecturing.
- **Facilitator/parent** — configures language preferences and reviews transcript history.

## 2. Functional requirements — LVC workflow

| ID | Requirement | Phase |
| --- | --- | --- |
| FR-1 | Capture teacher speech from microphone with voice activity detection | 2 |
| FR-2 | Generate live captions (original transcript) with partial and final segments | 2 |
| FR-3 | Translate captions into the student's selected target language | 2 |
| FR-4 | Support selectable source and target languages (priority: Filipino `tl`/`fil`, English `en`, Taglish) | 2 |
| FR-5 | Detect educational concepts from the lecture transcript | 2 |
| FR-6 | Suggest relevant interactive scientific visualizations based on detected concepts | 2 |
| FR-7 | Render visualizations with individually selectable components carrying metadata | 2 |
| FR-8 | Generate editable questions from the selected component and a communication intent | 2 |
| FR-9 | Speak (browser TTS) or display the student-approved question | 2 |
| FR-10 | Provide a communication grid (lightweight AAC-style board) for student responses | 2 |
| FR-11 | Persist transcript history for review | 2+ |
| FR-12 | AI assistant for follow-up explanations (NVIDIA API) | 2 |

### Visualization requirements

Initial visualizers (lightweight custom implementations with JSXGraph/SVG/Canvas; not built in Phase 1):

1. Ohm's law (V = I·R, draggable/adjustable components)
2. Projectile motion
3. Newton's laws
4. Mathematical functions (math.js evaluation, plot interaction)
5. Sorting algorithms

Optional extensions (later phases): logic gates, wave interference, molecular structures (3Dmol.js candidate).

Each visualizer must expose **selectable elements** with identifiable metadata (id, label, type, physics/math properties) so the Visual Question Builder can reference them (FR-7/FR-8).

### Language requirements

- Priority: **Filipino, English, Taglish** (code-switched English-Filipino).
- Additional target languages only where the selected translation engine permits.
- Whisper transcribes Tagalog (`tl`) and English (`en`); code-switched audio is transcribed as one language per segment (documented Whisper limitation).
- Taglish-aware translation is handled by the NVIDIA LLM translation provider; Argos handles single-direction en↔tl offline.

## 3. Non-functional requirements

| ID | Requirement | Target / constraint |
| --- | --- | --- |
| NFR-1 | Hardware | Ryzen 3 5300U (4C/8T), ~6 GB usable RAM, no CUDA. CPU-only INT8 inference. |
| NFR-2 | Transcription latency | Partial captions within ~2 s of speech; final within ~4 s (to be benchmarked). |
| NFR-3 | Translation latency | < 3 s for a caption segment (Argos local: expected < 0.5 s; NVIDIA API: network-bound). |
| NFR-4 | Question generation latency | < 10 s end-to-end (NVIDIA API). |
| NFR-5 | Offline capability | Transcription + en↔tl translation fully offline (Argos). Internet needed only for NVIDIA features. |
| NFR-6 | Accessibility | Large legible text, high contrast, keyboard operable, TTS output, no audio-only information. |
| NFR-7 | Privacy | API keys server-side only; never sent to frontend; transcripts stored locally only. |
| NFR-8 | Memory discipline | One model loaded at a time; Whisper tiny/base only; no Medium/Large without approval. |
| NFR-9 | Hackathon scope | Prefer existing repos/models/libraries; no model training; no Docker/Redis/PostgreSQL. |

## 4. Scope boundaries

**In scope (Phase 1, done):** environment setup, technology selection and verification, project scaffold, dependency installation, contracts documentation, smoke tests.

**In scope (Phase 2):** LVC pipeline implementation (FR-1…FR-9), five initial visualizers, communication grid, minimal persistence.

**Out of scope:** model training/fine-tuning, user accounts/authentication, mobile apps, production deployment, commercial licensing deep-dives.

## 5. Known limitations (documented, accepted for hackathon)

- Whisper `translate` task only outputs English; arbitrary target languages require a separate translation step (handled by Argos/NVIDIA providers).
- Whisper handles one language per segment; Taglish audio is transcribed under whichever language dominates — the LLM translation provider then normalizes Taglish input.
- Argos OPUS-MT en↔tl quality is moderate (OPUS-MT benchmarks: tl→en BLEU ≈ 35, en→tl BLEU ≈ 27); NVIDIA provider available for higher quality.
- Browser TTS on Windows exposes English voices only (Microsoft David/Zira en-US); **no Filipino TTS voice** — Filipino output is displayed as text and can be read aloud by an English voice as fallback. Piper1-gpl (GPL-3.0) is a documented offline fallback option, not integrated in Phase 1.
- FFmpeg is not installed system-wide; audio decoding uses PyAV (bundled with faster-whisper).
