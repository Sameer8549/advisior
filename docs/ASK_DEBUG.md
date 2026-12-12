# Ask-the-Advisor Root Cause Debug Report (`docs/ASK_DEBUG.md`)

Generated from live reproduction and targeted diagnostics against the unmodified codebase (`C:\dev\advisior`) on `2026-12-12`.

---

## 1. Live Playwright Reproduction (`frontend/e2e/askAdvisor.spec.ts`)

Command run against live Uvicorn (`0.0.0.0:8000`) and Vite preview (`0.0.0.0:4173`) in Chromium:
```powershell
pnpm exec playwright test e2e/askAdvisor.spec.ts --project=chromium
```
Result: **`5/5 FAILED`** across `en`, `kn`, `hi`, `te`, `ta`:

| Lang | Prompt Observed | `request_id` (`X-Request-ID`) | Elapsed to UI Render | Network / Headers | Observed Failure Behaviour |
| --- | --- | --- | --- | --- | --- |
| `en` | `"Should I sow tomorrow?"` | `19323c8698404fbbb192fc717a3dab0e` | `3485 ms` (> 3 s) | `200`, `cache-control: no-store`, **`x-accel-buffering: null`** | Missing `X-Accel-Buffering: no`; backend `task-3254.log` logged `duration_ms: 0.0` with zero pipeline/stage details; `"What is PM-KISAN?"` traced separately failed post-check + regen and fell back with `grounded: False, degraded: True`. |
| `kn` | `"ನಾಳೆ ಬಿತ್ತನೆ ಮಾಡಬಹುದೇ?"` | `e0d84bd00a0c4883ba64dfd30f5f9c35` | `6243 ms` (> 3 s) | `200`, `x-accel-buffering: null` | Slow non-streamed burst; raw `[tool:get_sowing_days]` bracket tag leaked into `.ask-answer-body` user prose; missing `X-Accel-Buffering: no`. |
| `hi` | `"क्या मुझे कल बुवाई करनी चाहिए?"` | `b94c0d41254043b0b5354dc2f2017d46` | `4701 ms` (> 3 s) | `200`, `x-accel-buffering: null` | Hit Groq `429` (`openai/gpt-oss-120b` `8,000 TPM` limit) with no retry -> silently returned degraded extractive text (`"ग्रोक़ सेवा अस्थायी रूप से अनुपलब्ध है..."`) without explicit `"answers from sources only"` UI banner. |
| `te` | `"రేపు విత్తనాలు వేయవచ్చా?"` | `461feff3d9304a7e9e9e60140571cbc2` | `5257 ms` (> 3 s) | `200`, `x-accel-buffering: null` | LLM skipped calling `get_sowing_days` (`tool_choice="auto"`) and falsely returned `"నాకు ఇది ధృవీకరించబడలేదు..."` (`"I don't have this verified. Please call Kisan Call Centre at 1800-180-1551"`). |
| `ta` | `"நாளை விதைக்கலாமா?"` | `631aa41554404f4cb7c98644a13a1223` | `5883 ms` (> 3 s) | `200`, `x-accel-buffering: null` | Hit Groq `429` (`Limit 8000, Used 6720, Requested 1307. Please try again in 202.5ms`) on `openai/gpt-oss-120b` with no retry -> degraded extractive text. |

### Wire-Level SSE Timing Trace (`POST http://127.0.0.1:8000/v1/ask`, `"What is PM-KISAN?"`, `request_id=aadc7b6215314f7084c68b97693df72c`)
- `[+63.0ms] event: status -> {"stage": "starting"}`
- **4.08 second silence** while `answer_ask_question()` executed synchronously inside `stream_ask_sse()`
- `[+4141.0ms .. +4157.0ms]`: ALL 5 remaining `status` events + ALL 20 fake 4-word `token` events + `done` emitted together in 16 ms (`Showing verified source passages...`, `grounded=False`, `degraded=True`, `regenerated=True`).

---

## 2. Diagnostic Checklist (Pass / Fail + Evidence)

| Area | Check | Status | Evidence |
| --- | --- | --- | --- |
| **Groq** | `GROQ_API_KEY` valid & all configured models in `/models` | **PASS** | `validate_models()` returned `11` available models, `missing: []`; `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `openai/gpt-oss-safeguard-20b` all present. |
| **Groq** | `json_schema` / tool-calling / `429` handling | **FAIL** | 1) `GROQ_MODEL_FAST` (`openai/gpt-oss-20b`) passes `json_schema` (`469ms`), **but** `GROQ_MODEL_GUARD` (`openai/gpt-oss-safeguard-20b`) is missing from `STRICT_JSON_SCHEMA_MODELS` in `groq.py:24` and fails with `HTTP 400 json_validate_failed`. 2) `openai/gpt-oss-120b` has an **8,000 TPM** cap and returns `429` (`retry-after: ~202.5ms`) during consecutive queries; `BaseProviderClient.request_raw` (`base.py:344`) forces `attempts = 1` when `idempotent=False`, never honoring short `Retry-After` on `POST /chat/completions` and incrementing circuit-breaker failures on `429`. 3) LLM skipped calling `get_sowing_days` in Telugu when `tool_choice="auto"`. |
| **KB Index** | Index built (`scripts/build_kb.py`) & non-empty | **PASS** | `backend/app/data/kb_index.json` exists (`16,525` bytes, `24` chunks); `scripts/build_kb.py` succeeds. |
| **KB Startup** | Index loaded at startup & fails loudly if empty | **FAIL** | `backend/app/main.py` (`lifespan`) never calls `load_kb_index()` and does not assert `len(kb.chunks) > 0` at startup. |
| **Translate / Lang** | No Sarvam call on English; language restricted to `en,kn,hi,te,ta` | **PASS** | `answer_ask_question` skips translate when `resolved_lang == "en"`; `Sarvam` translated `kn` (`1094ms`), `hi` (`812ms`), `te` (`610ms`), `ta` (`672ms`) cleanly; `LangCode` Literal enforces 422 on invalid codes. (`client.ts` passes UI `locale` as explicit `lang`, overriding auto script ID when user types a different language in an `en` session.) |
| **Safety Classifier** | Scope routing & schema reliability | **PASS** *(on `FAST`)* / **FAIL** *(on `GUARD`)* | `classify_question_safety` passed on all 5 languages using `GROQ_MODEL_FAST`; using `GROQ_MODEL_GUARD` currently throws `400 json_validate_failed`. |
| **Post-Checks** | Citation & numeric grounding checks + logging | **FAIL** | 1) LLM emits `[source_chunk:scheme:pm_kisan]` matching the `<source_chunk id="...">` XML tag; `verify_grounded_answer` (`ask.py:162`) only accepts `[scheme:pm_kisan]`, rejecting valid answers + regenerations and causing `"What is PM-KISAN?"` to degrade every time. 2) `_extractive_fallback` (`ask.py:430`) slices `chunk.text[:220]` across multi-sentence chunks (`helpline:kcc`), placing `[chunk.id]` only at the end so sentence 3 fails citation check (`grounded=False`). 3) Zero logging of which post-check rule failed. |
| **Streaming** | `BaseHTTPMiddleware`, headers, `stream_ask_sse`, Vite proxy, `fetch` reader | **FAIL** | 1) `stream_ask_sse` (`ask.py:845`) collects status events into a list until `answer_ask_question()` finishes, then emits fake 4-word chunks in 16 ms instead of real token streaming. 2) `SecurityAndLoggingMiddleware` subclasses Starlette `BaseHTTPMiddleware` (`middleware.py:57`), wrapping response bodies and logging `duration_ms: 0.0` before stream completion. 3) Missing `X-Accel-Buffering: no` and `Cache-Control: no-cache, no-store, no-transform` headers on `/v1/ask`. 4) Frontend `streamAskAdvisor` (`client.ts:362`) ignores `event: token` completely. (Note: `client.ts` correctly uses `fetch` + `ReadableStream` rather than `EventSource`, and `vite.config.ts` has no proxy buffering.) |
| **Frontend & Infra** | SW, CSP, CORS, rate limit, size limit, i18n, UI states | **FAIL** *(UI states & stage i18n)* / **PASS** *(infra)* | **PASS**: `public/sw.js` ignores non-`GET` and `/v1/ask`; no blocking CSP; `OPTIONS /v1/ask` returns `200` with `ACAO`; rate limit `60/60s` & body limit `65536` do not block `/v1/ask`. **FAIL**: UI has no 20s timeout, no Retry button on error, shows a blank card (`result === null && error === false`) if SSE closes without `event: done`, lacks an `"answers from sources only"` fallback notice on `degraded`, leaks raw `[chunk_id]`/`[tool:...]` tags in `.ask-answer-body`, displays untranslated backend stage slugs in the submit button, and lacks an `"Ask about this crop"` button passing crop/location/season/soil context from `ResultsScreen.tsx`. |
| **Live Tool Arg Edge Case** | `_get_sowing_days` receiving unmapped crop strings like `"any"` | **FAIL** | Caught during 75-Q live eval (`en_05`): when Groq passed `{"crop": "any"}` to `get_sowing_days`, `get_advisor_days` raised `HTTPException(422, "Unknown crop id: 'any'")`, aborting the stream cleanly before completion. |
