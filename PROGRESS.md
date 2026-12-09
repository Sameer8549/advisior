# Advisior (Crop Advisor) — Project Progress

Status values follow `AGENTS.md`: `PASS`, `FAIL`, `PARTIAL`, `BLOCKED` (or `PENDING` for unstarted future phases).

| Phase | Name | Status | Notes |
| --- | --- | --- | --- |
| 0 | Bootstrap & Repo Setup | PASS | Repo initialized at `C:\dev\advisior` on `main`; `AGENTS.md`, workflows, `.gitignore`, `backend/.env.example`, frontend extracted and `pnpm build` verified, Windows scripts and docs created. |
| 1 | Backend Core, Config, Provenance & Health | PASS | Python 3.11 FastAPI app under `/v1`, Pydantic v2 enums/schemas, CORS (`FRONTEND_ORIGIN`), `TRUSTED_PROXY_COUNT` rate limiter, body size cap, readable 422s, JSON logs without PII, `/health` & `/ready`. |
| 2 | Deterministic Crop Advisor & ML Pipeline | PASS | `crops.json` (8 crops, `TODO-VERIFY` + `source`), `reasons.json`, deterministic rule scoring + season exclusion + `improve[]`, `ml/train.py` + `coverage.json` + `model.joblib` (sklearn version check), 20 golden cases + unit/API tests. |
| 2.5 | External Provider Clients & Resilience Layer | PASS | Built `backend/app/providers/` (`base.py`, `groq.py`, `sarvam.py`, `gnani.py`, `openmeteo.py`, `agmarknet.py`, `registry.py`) with async `httpx`, jittered idempotent retries, `Retry-After` on 429, circuit breaker, budgets, key redaction, 60s cached probes, Groq startup model validation, TLS 1.2 + User-Agent compatibility for Agmarknet, and unit/live contract tests (all 5 live providers passing). |
| 3 | Weather & Sowing Windows (Open-Meteo) | PASS | `GET /v1/weather` (hourly precip/temp/wind/soil moisture/ET0 + 7d daily, 15-min cache, attribution & `fetched_at`), `GET /v1/outlook` (7-year archive mean mapped to `<400`/`400-800`/`>800` mm, 24h rounded-coord cache), `GET /v1/advisor/days` (deterministic `good`/`wait`/`avoid` rules for `sowing`, `irrigation`, `spraying`, `harvest` + rain/heat/wind alerts in all 5 langs, thresholds marked `TODO-VERIFY`, zero LLM); wired into Home/Location/Schedule UI with explicit `unavailable` state; verified across all 8 Karnataka points x 3 seasons (`15` live passed, `62` unit passed in `docs/TEST_RESULTS.md`). |
| 4 | Mandi Prices & MSP (data.gov.in Agmarknet) | PASS | `GET /v1/mandi/prices` (`resource/9ef84268-d588-465a-a308-a864a43d0070`, crop ID -> Agmarknet commodity mapping, min/max/modal + market + arrival date + nearest-first haversine ordering via `karnataka_markets.json`, latest snapshot labeling with `historical_supported: false`), `GET /v1/mandi/markets`, `backend/app/data/msp.json` (`2026-27` MSP/FRP `TODO-VERIFY` + `source_url`), honest empty/unavailable states, never feeds crop ranking; wired into Mandi/MSP UI and verified via `test_mandi.py` + live Agmarknet tests. |
| 5 | Voice-First 5 Languages (`en`, `kn`, `hi`, `te`, `ta`) | PASS | Strict 5-language scope (`AGENTS.md`, `languages.json`, `GET /v1/languages`, `Literal` schemas), extracted `frontend/src/i18n/{en,kn,hi,te,ta}.json` (Sarvam Translate `_meta.machine_translated=true`, `kn`/`hi` verbatim preserved, dismissible per-session AI notice banner), 5 Anek fonts only, localized `crops.json`/`day_advice.json`/`reasons.json`, REST `/v1/voice/transcribe`, `/v1/voice/speak` (disk-cached + streaming), `/v1/understand` (Sarvam Translate + `GROQ_MODEL_FAST` + `synonyms/*.json` cross-check + chip confirmation gating), `scripts/check_language_scope.py` wired into `scripts/collect_results.py`, `docs/VOICE_REPORT.md`, and `docs/TEST_RESULTS.md` (`57` unit passed, `6` live passed, `tsc` 0 errors, `vite build` & `ruff` & audits `PASS`). |
| 6 | Soil Health Card Reader (Sarvam Vision) | PENDING | Transient image OCR extraction, review/edit flow, zero image/PII logging. |
| 7 | Grounded Ask-the-Advisor & Schemes | PENDING | Guarded `GROQ_MODEL_GUARD` + `GROQ_MODEL_REASONING`, cited answers, Kisan Call Centre fallback, schemes & helpline. |
| 8 | Planner, Reminders & Offline PWA | PENDING | Crop calendar, Web Push (VAPID), service worker offline shell & cache-age banners. |
| 9 | Full End-to-End Verification & Polish | PENDING | `scripts/collect_results.py` returning `READY` (all checks `PASS`), multi-browser Playwright + Lighthouse + browser walkthrough. |

## Phase 1 & 2 + Provider Layer Checklist
- [x] Python 3.11 `backend/.venv` with pinned FastAPI, Pydantic v2, scikit-learn, numpy, pandas, joblib, pytest, pytest-asyncio, ruff
- [x] Enums (`soil`, `season`, `rain`, `water`) and `backend/app/data/crops.json` + `reasons.json`
- [x] Deterministic rule score `100*(0.35*soil + 0.30*season + 0.20*rain + 0.15*water)`, season hard exclusion, fit 1-5, `excluded[]`, `improve[]`, `no_strong_match`
- [x] `POST /v1/recommend` returning exact `CropResult` shape, `GET /v1/crops`, `GET /health`, `GET /ready`
- [x] `ml/train.py` (`# %%` cells), `ml/coverage.json`, `model.joblib` (`compress=3`), `model_meta.json` (`sklearn_version` check)
- [x] `soil_card {n, p, k, ph}` bounded `[-10, +10]` ML adjustment for covered crops only
- [x] Security middleware (CORS, `X-Forwarded-For` + `TRUSTED_PROXY_COUNT` rate limit, body size limit, readable 422s, JSON logs)
- [x] `backend/app/providers/` async `httpx` clients (`groq`, `sarvam`, `gnani`, `openmeteo`, `agmarknet`) + 60s cached `/ready` probes + Groq startup model verification
- [x] Unit tests (`backend/tests/golden.json` 20 cases + `test_rules.py`, `test_ml.py`, `test_api.py`, `test_providers_unit.py`) passing
- [x] Live contract tests (`test_live_providers.py`): all 5 providers passed (Open-Meteo, Groq, Sarvam, Gnani, Agmarknet) -> `PASS`

## Phase 5 Checklist (Strict 5 Languages & Voice Pipeline)
- [x] `AGENTS.md` updated with strict 5-language rule (`en`, `kn`, `hi`, `te`, `ta`); disallowed fonts (`Anek Bangla`, `Anek Gujarati`, `Anek Malayalam`) and UI languages (`Malayalam`, `Marathi`) removed
- [x] `backend/app/data/languages.json`, `GET /v1/languages`, and `LangCode = Literal["en", "kn", "hi", "te", "ta"]` with `422` validation across all routes
- [x] All UI copy extracted from `frontend/src/App.tsx` to `frontend/src/i18n/{en,kn,hi,te,ta}.json`; `kn`/`hi` preserved verbatim; `te`/`ta` & missing keys generated via `scripts/translate_i18n.py`; localized `crops.json`, `day_advice.json`, `reasons.json`; dismissible per-session AI notice banner
- [x] REST `/v1/voice/transcribe` (Sarvam -> Gnani -> Groq Whisper flagged low confidence -> `{fallback:"tiles"}`; 15s/2MB cap; client `webm/opus` & `mp4/aac` -> 16 kHz mono WAV fallback; Catalyst AppSail 30s HTTP/Data Streams rationale documented)
- [x] REST `/v1/voice/speak` (Sarvam -> Gnani -> `{fallback:"browser"}`, disk-cached by `hash(text+lang+voice+provider)`, HTTP streaming)
- [x] REST `/v1/understand` (Sarvam Translate -> `GROQ_MODEL_FAST` strict `json_schema` -> `synonyms/{en,kn,hi,te,ta}.json` cross-check -> interactive confirmation chips, never auto-submitting)
- [x] `scripts/check_language_scope.py` wired into `scripts/collect_results.py`, unit tests (`test_i18n.py`, `test_voice.py` -> `57` unit tests `PASS`), live 5-language TTS->STT->understand evaluation (`test_live_voice.py` -> `6` live tests `PASS`, `docs/VOICE_REPORT.md`)

## Phase 3 & 4 Checklist (Weather, Advisory Days, Mandi Prices & MSP)
- [x] `GET /v1/weather`, `GET /v1/outlook` (7-year archive + `<400`/`400-800`/`>800` thresholds), and `GET /v1/advisor/days` (deterministic `good`/`wait`/`avoid` rules + 5-lang `day_advice.json` + rain/heat/wind alerts, `TODO-VERIFY` thresholds)
- [x] `GET /v1/mandi/prices`, `GET /v1/mandi/markets`, `backend/app/data/msp.json` (`2026-27` MSP/FRP marked `TODO-VERIFY`), `karnataka_markets.json` nearest-first ordering, honest empty/unavailable states, strictly decoupled from crop ranking
- [x] Frontend `LocationScreen`, `Home` weather/outlook strip, `AdvisorDaysSheet`, and `MandiSheet` wired to live APIs with 5-language i18n copy (`tsc` 0 errors, `vite build` passed)
- [x] Full verification via `scripts/collect_results.py` -> `62` unit passed (`test_weather_days.py`, `test_mandi.py`, etc.), `15` live passed (`8` Karnataka points x `3` seasons + live Agmarknet & voice), `ruff` & audits `PASS`
