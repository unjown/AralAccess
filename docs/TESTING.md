# TESTING

Smoke tests executed during Phase 1 (2026-12-17) on the target hardware (Ryzen 3 5300U, ~1.4 GB free RAM at test time, CPU-only). **All results below were actually executed** — nothing fabricated.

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

## 3. Manual tests (require a human — pending)

### 3.1 Live microphone capture
1. Windows sound settings → confirm Realtek HD Audio microphone is default input and not muted.
2. Phase 2 will wire mic → AudioWorklet → `/ws/transcribe`. Until then, verify device in `Settings → Sound → Input` and speak-check with the Windows Voice Recorder.
3. Recorded devices on this machine: AMD Streaming, AMD HD Audio, Realtek HD Audio (mic path), VB-Audio Virtual Cable.

### 3.2 Browser TTS (Filipino limitation)
- Windows speechSynthesis exposes **en-US only** (Microsoft David Desktop, Microsoft Zira Desktop). **No Filipino voice exists** on this machine/browser.
- Fallback strategy: display Filipino text on screen; optionally read aloud with an English voice (pronunciation of Tagalog by an en-US voice is imperfect but intelligible).
- Piper1-gpl (GPL-3.0) remains the documented offline upgrade path; no Filipino Piper voice expected either.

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