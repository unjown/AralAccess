# TESTING

## Frontend density refinement — 2026-12-17

| Check | Actual result |
| --- | --- |
| Frontend `npm run build` | Passed; TypeScript clean, 34 modules; Vite reports the existing Newton 3D chunk at 558.48 kB minified (137.59 kB gzip) |
| Frontend `npm run lint` | Passed with no output |
| Desktop and mobile browser viewport inspection | Not executed: the in-app browser host returned `The browser access host is unavailable` when opening `http://127.0.0.1:5173/` |
| Source layout review | Confirmed 68px desktop header, compact mobile header/bottom navigation, 55/45 desktop Listen grid, and single-column layout at widths <=800px; source review is not rendered browser validation |
| Backend and audio regression tests | Not run for this frontend-only refinement; backend and audio files were not modified |

The viewport, horizontal overflow, keyboard navigation and touch-target checks remain pending in an available browser. No browser interaction pass is claimed.

## Inline visualization upgrade — 2026-12-17

- Backend: `cd backend && .venv\Scripts\python.exe -m pytest -q` → **100 passed in 59.21 s**.
- Frontend: `npm run build` passed; `npm run lint` passed without warnings. `node --test tests/calculations.test.ts tests/sceneConfig.test.ts` → **9 passed**.
- Real recorded-audio WebSocket sample, repeated twice on one backend process: each run returned 3 final captions, 3 matching translations, 0 translation failures, and an `ohms_law` concept event at confidence 0.98. Run 1 caption delays from segment end: 3.848, 7.765, 4.540 s; translation after caption: 0.359, 0.859, 1.313 s; peak backend RSS 1038.4 MiB. Run 2: 5.516, 9.438, 11.750 s; translation after caption: 0.578, 2.171, 1.734 s; peak RSS 1133.7 MiB. The second run had overlapping repeated ASR wording.
- User reports browser tab audio works. This turn did not automate browser visuals or WebGL fallback because the browser host was unavailable. Full live inline question approval remains an acceptance check.

## Classroom refinement verification — 2026-12-17

| Check | Actual result |
| --- | --- |
| Backend full suite, run from `backend` | `98 passed in 61.17s` after the final glossary wording adjustment |
| Frontend `npm run build` | Passed, TypeScript clean, 24 modules, JS 252.05 kB / 78.24 kB gzip |
| Frontend `npm run lint` | Passed with no output |
| Visualizer regression tests | `node --test tests/calculations.test.ts`: 4 passed |
| Scientific translation examples | 8 local Argos examples recorded in `SCIENTIFIC_TRANSLATION_EXAMPLES.json`; both raw and refined text retained |
| Browser UI, microphone and tab sharing | Not executed: browser tab host unavailable; automatic approval review rejected a Chrome tab switch from a signed-in Oracle Cloud page as an uncertain target |

The recorded-audio live WebSocket benchmark from Phase 4 used `scripts/samples/english_sample.wav` (16.247 s) and `scripts/benchmark_live_ws.py`, not browser microphone or tab capture. `phase4_benchmark.json` records 3 final captions, 3 matching `translation.final` events, 0 translation failures, and `ohms_law` detection. Measured delays from each segment end to final caption: 5.886, 5.745, 5.839 s; translation after each caption: 0.328, 0.969, 0.297 s. Peak backend RSS was 1038.9 MiB, CPU 79.25 s over 23.55 s wall time. This is one sample run, not a mobile or classroom performance benchmark.

### Manual browser acceptance still required

1. Start backend and frontend with `DEMO_GUIDE.md` commands, wait for `/ready`, then open the Vite localhost URL in desktop Chrome or Edge.
2. In another tab, play an educational Ohm's law video. In Listen select **Browser tab audio**, English and Filipino; click **Start listening** and choose that tab with **Share tab audio** enabled. Confirm captions and paired translations arrive, then pause/resume, stop sharing from the browser, and verify AralAccess changes status and can start again.
3. Repeat using **Microphone** and live speech; this is a separate test from recorded-audio integration. Deny permission once and verify the error and fallback controls.
4. Open the suggested visualization; change scientific parameters, choose Resistor, generate/edit a question, approve/display, then approve/speak only after checking an installed voice. Verify Speak lesson vocabulary, Ask streaming response, and Lessons transcript persistence.
5. Repeat at 360 px and 390 px mobile widths, large text, keyboard only and dark theme. Check horizontal overflow, touch targets, focus order and the tab-capture unsupported message on mobile.

Browser console errors, screenshots, voice availability and capture cleanup could not be observed. The browser tab host was unavailable; a native Chrome tab switch was rejected by automatic approval review because Chrome was focused on a signed-in Oracle Cloud page and the target was considered uncertain. No Oracle Cloud action was taken. The source contains explicit resource cleanup, but runtime validation is pending.

## Phase 3 verification — 2026-12-17

From the repository root, `backend\.venv\Scripts\python.exe -m pytest -q -m "not integration"`: **90 passed, 4 deselected** in 15.58 s. Invoking pytest from the root produced an unregistered `integration` marker warning because its configuration is in `backend\pytest.ini`.

Full `backend\.venv\Scripts\python.exe -m pytest -q`: **93 passed, 1 failed** in 72.66 s. The failing test was `test_live_ws_pipeline_with_real_whisper_and_argos`: final captions and concept detection occurred, but the assertion requiring a `translation.final` event failed. This may be timing dependent; it has not been diagnosed or fixed.

`npm run build` in `frontend`: passed. `npm run lint`: passed with React hook warnings.

Real uvicorn startup succeeded. `/ready` returned ready with transcription/database/translation checks ok; `/languages` returned translation targets `tl` and `en`; `/providers` reported local Whisper and Argos ready. These checks do not establish end-to-end browser microphone behavior.

The six requested end-to-end scenarios, accessible screen reader test, performance metrics and scientific calculation audit remain open. Do not report demo latency or accessibility outcomes until measured.

Smoke tests executed during Phase 1 (2026-12-17) on the target hardware (Ryzen 3 5300U, ~1.4 GB free RAM at test time, CPU-only). **All results below were actually executed** — nothing fabricated. Phase 2 results are in §5–§7.

## 1. Test matrix — results

| # | Test | Command | Result |
| --- | --- | --- | --- |
| 1 | Backend unit tests (health + WS skeleton) | `cd backend && ..\backend\.venv\Scripts\python.exe -m pytest -q` | **PASS** — 2 passed in 1.49 s |
| 2 | FastAPI real startup | uvicorn on :8123 + `Invoke-WebRequest /health` | **PASS** — HTTP 200 `{"status":"ok","service":"AralAccess","version":"0.1.0"}` |
| 3 | Frontend production build | `cd frontend && npm run build` | **PASS** — tsc clean, built in 482 ms (JS 219 kB / gzip 68.5 kB, CSS 7.25 kB) |
| 4 | Frontend dev server | `npm run dev -- --port 5199` + HTTP GET | **PASS** — HTTP 200, Vite ready in 937 ms |
| 5 | Whisper tiny — English | `scripts\transcribe_sample.py scripts\samples\english_sample.wav en tiny` | **PASS** — lang `en` p=1.00; 16.25 s audio → 2.42 s (RTF 0.15); RAM peak 272 MB; text correct ("ohms law" missing apostrophe only) |
| 6 | Whisper tiny — Tagalog | `scripts\transcribe_sample.py scripts\samples\filipino_sample.mp3 tl tiny` | **PASS (with errors)** — lang `tl` p=1.00; 12.48 s → 2.71 s (RTF 0.22); RAM peak 257 MB; errors: "umagasa", "katombas", "umslu" (for Ohm's law), "Mayro ang bangmigustong" |
| 7 | Whisper base — English | same script, `en base` | **PASS** — p=1.00; 16.25 s → 5.00 s (RTF 0.31); RAM peak 374 MB; fully correct incl. "Ohm's law" |
| 8 | Whisper base — Tagalog | same script, `tl base` | **PASS** — p=1.00; 12.48 s → 2.77 s (RTF 0.22); RAM peak 358 MB; "katumbas" ✓, "Mayroon bang may gusto magtanong" ✓; code-switched "Ohm's law" → "om slu" (expected Whisper limitation) |
| 9 | Argos package install | `scripts\install_argos_models.py` | **PASS** — en→tl 69.3 MB (14.8 s), tl→en 71.5 MB (7.2 s); exactly 2 Tagalog-related packages exist |
| 10 | Argos translation (production provider path) | `scripts\translate_sample.py` | **PASS** — en→tl warm 0.2 s ("batas ni Ohm" ✓), tl→en 0.2–0.6 s ✓; first call 12.7 s (sentencizer init). Known OPUS-MT context errors: "current"→"kasalukuyang panahon"/"generation" |
| 11 | NVIDIA API key + models | `scripts\nvidia_test.py` | **PASS** — key valid; 33 models; list 12.4 s |
| 12 | NVIDIA translation quality | `scripts\nvidia_test.py nvidia/nemotron-3.5-bolt-e4b` | **PASS** — en→fil ✓ ("Magandang umaga, klase... batas ni Ohm"), fil→en ✓, taglish→en ✓; cold 12.95 s, warm 0.46–0.69 s |
| 13 | NVIDIA alternate model | `scripts\nvidia_test.py qwen/qwen4-35b-a3b` | **PASS** — all 3 prompts ✓; warm ~0.6 s |
| 14 | Model downloads recorded | `dir /s models` | base 147,882,941 B; tiny 78,203,619 B (warm model load ~2 s; first load includes download) |

### Rejected during testing (recorded, do not retry blindly)

- `meta/llama-3.1-8b-instruct` → HTTP 410 (delisted from this endpoint).
- `google/gemma-3-4b-it` → HTTP 404 on chat completions (listed but not served).
- `z-ai/glm-5.3-flash` → empty content on 2/3 prompts (reasoning-token behavior with max_tokens=200); Taglish prompt worked.
- argostranslate 1.11 default (STANZA) sentencizer → `ValueError: No processors to load for language tl` (stanza has no Tagalog). **Fix applied:** `settings.chunk_type = ChunkType.SPACY` in `ArgosTranslationProvider` (uses `xx_sent_ud_sm`, 4.3 MB, language-independent).
- MiniSBD chunk path → `SSL: CERTIFICATE_VERIFY_FAILED` downloading its model via urllib on this machine. Avoided by the SPACY fix.
- gTTS `lang="fil"` → rejected by Google endpoint; `lang="tl"` works.

## 2. Benchmark summary — model selection decision

| Metric | tiny | base | Decision |
| --- | --- | --- | --- |
| English RTF | 0.15 | 0.31 | both real-time+ |
| Tagalog RTF | 0.22 | 0.22 | equal |
| RAM peak | ~270 MB | ~370 MB | both fit comfortably |
| Tagalog accuracy | noticeable errors | clearly better | **base wins** |

**Selected: Whisper `base` INT8 primary, `tiny` fallback (low-RAM mode).** Small not needed (policy: benchmark Base before considering Small — base is sufficient). Medium+ forbidden without approval.

## 3. (moved) Manual tests → §7

## 4. How to re-run everything

```bat
:: from project root
powershell -ExecutionPolicy Bypass -File scripts\make_english_sample.ps1
backend\.venv\Scripts\python.exe scripts\make_filipino_sample.py
backend\.venv\Scripts\python.exe scripts\transcribe_sample.py scripts\samples\english_sample.wav en base
backend\.venv\Scripts\python.exe scripts\transcribe_sample.py scripts\samples\filipino_sample.mp3 tl base
backend\.venv\Scripts\python.exe scripts\install_argos_models.py
backend\.venv\Scripts\python.exe scripts\translate_sample.py
backend\.venv\Scripts\python.exe scripts\nvidia_test.py nvidia/nemotron-3.5-bolt-e4b
cd backend && .venv\Scripts\python.exe -m pytest -q
cd frontend && npm run build
```

Note: `transcribe_sample.py` prints RAM/latency per run; `NVIDIA_API_KEY` must be set (it is, at user level).

## 5. Phase 2 backend test suite (2026-12-17)

Run from `backend\` with the venv activated (`.venv\Scripts\activate`):

```bat
python -m pytest -q                      :: everything (unit + integration)
python -m pytest -m "not integration"    :: unit tests only (no network, stubbed models)
python -m pytest -m integration          :: real-model tests only
```

**Result: 94 passed in 56.22 s** (90 unit ≈ 13–17 s; 4 integration ≈ 48 s). No skips on this machine (NVIDIA key present).

### Mocked vs. real separation (explicit)

- **Unit tests (90)** — no network, no heavy models: transcription engine stubbed via a `ScriptedEngine` (canned segments), translation via `StubTranslationProvider` (injectable delay/failure), LLM paths disabled by an autouse fixture even when `NVIDIA_API_KEY` is present. They cover: startup/lifespan, config defaults + env override, `/health`/`/ready`/`/providers`/`/languages` shapes, WS protocol (ready/ping/start/started, pause/resume/stop, invalid_state, bad sampleRateHz, unknown_message_type, invalid_json), full WS pipeline (partial → final → concept.detected → translation.final → stopped), translation timeout + provider error + cache hit + source==target skip, model-load failure → `model_unavailable`, disconnect cleanup, persistence + context updates, concept detection (EN/FIL/Taglish examples, hysteresis weak-block/strong-switch/stale-switch), visualization schema (catalog completeness, bilingual labels, defaults, strict 422 validation, coercion), question builder (templates EN/FIL/Taglish, intent aliases, custom, all 5 concepts, non-persistence), AAC vocabulary (categories, labels, enrichment, keyword filter), sessions CRUD + 404 + reset + export + save question/viz, transcripts pagination, transcribe file/text paths (translation, auto-detect, 413 size cap, 422 empty), error envelope.
- **Integration tests (4, marker `integration`)** — real models, real audio:
    1. **Live WS pipeline** — feeds `scripts/samples/english_sample.wav` (22050 Hz mono PCM16, 16.25 s, Ohm's-law speech) through `/ws/transcribe` declaring `sampleRateHz: 22050` (exercises resampling): asserts finals exist with English words, `translationStatus: pending` on finals, `ohms_law` concept detected, `translation.final` via local Argos.
    2. **Real Argos en→tl** via `POST /api/transcribe/text`.
    3. **Real NVIDIA questions** (custom intent; skipif no key).
    4. **Whisper on-demand load** through the service.

### Measured during Phase 2 testing (real, not estimated)

- Whisper base window transcription: fits the 0.25 s tick loop on 8 s windows (RTF well under 1 on this CPU); model load 2.3 s warm.
- Argos warm translation: 187–2140 ms per final segment; **cold first call ~13 s** (sentencizer init) → `TRANSLATION_TIMEOUT_SECONDS` default set to 15 s and startup warmup absorbs it.
- Live-WS manual run on the sample: 5 finals ("Good morning class.", "…learn about OMSLA." [Whisper base mishears "Ohm's law"], "Voltage equals current times resistance.", …), `concept.detected` ohms_law 0.95, 2 partials.
- Real-server REST: `/api/transcribe/text` on an Ohm's-law sentence → auto-detected `en`, Argos translation "Magandang klase sa umaga. Sa ngayon ay malalaman natin ang tungkol sa batas ni Ohm. Katumbas ang Voltage ng kasalukuyang panahon ng resistansiya." (known OPUS-MT context error "current"→"kasalukuyang panahon"), concept `ohms_law`. `/api/questions` ohms-law/resistor/what_if/tl → "Anong nangyayari sa koryente kapag tumaas ang resistance?" (3 template suggestions).

### Known quality caveats (do not over-claim)

- These tests verify **pipeline correctness**, not model quality. Translation accuracy and real-time mic performance are not benchmarked here beyond the numbers above.
- Whisper base mishears "Ohm's law" in the TTS-generated sample ("OMSLA"/"omes law"); live human speech is expected to be cleaner but is untested (needs a human, §7.1).
- Argos retains its Phase 1 context errors; NVIDIA provider is the quality path when internet is available.

## 6. Phase 2 real-server verification (2026-12-17)

`uvicorn app.main:app --port 8123` from `backend\` — **PASS**:

| Check | Result |
| --- | --- |
| Startup + lifespan | PASS — "Application startup complete"; background warmup logged "Whisper model base ready in 2.3s." then "Translation provider argos warmed up." (~17 s after start) |
| `GET /health` | PASS — 200 `{"status":"ok","service":"AralAccess","version":"0.1.0"}` |
| `GET /ready` | PASS — 200 `{"status":"ready","checks":[transcription ok "whisper base loaded", database ok, translation ok "argos"]}` |
| `GET /providers` | PASS — transcription faster-whisper local ready (base/cpu/int8); translation argos local ready; llm nvidia cloud ready (key configured) |
| `GET /languages` | PASS — 101 sources (auto + 100 Whisper codes), targets `tl,en`, default `tl`, provider `argos`, both providers listed with installed pairs |
| `GET /api/visualizations` | PASS — 5 definitions: ohms-law, projectile-motion, newtons-laws, math-functions, sorting-algorithms |
| `POST /api/transcribe/text` | PASS — auto-detect en, real Argos tl translation, ohms_law concept, `mode: text_input` note |
| `POST /api/questions` | PASS — template TL suggestion, 3 options, `source: template` |
| Shutdown | PASS — clean (process stopped; no errors on exit) |

## 7. Manual tests (require a human — still pending)

### 7.1 Live microphone capture
1. Windows sound settings → confirm Realtek HD Audio microphone is default input and not muted.
2. Phase 3 wires mic → AudioWorklet → `/ws/transcribe`. Until then, verify device in `Settings → Sound → Input` and speak-check with the Windows Voice Recorder. Backend-side, a manual WS client can feed any PCM16 source (the integration test does exactly this with a wav file).
3. Recorded devices on this machine: AMD Streaming, AMD HD Audio, Realtek HD Audio (mic path), VB-Audio Virtual Cable.

### 7.2 Browser TTS (Filipino limitation)
- Windows speechSynthesis exposes **en-US only** (Microsoft David Desktop, Microsoft Zira Desktop). **No Filipino voice exists** on this machine/browser.
- Fallback strategy: display Filipino text on screen; optionally read aloud with an English voice (pronunciation of Tagalog by an en-US voice is imperfect but intelligible).
- Piper1-gpl (GPL-3.0) remains the documented offline upgrade path; no Filipino Piper voice expected either.
