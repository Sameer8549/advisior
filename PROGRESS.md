# Advisior (Crop Advisor) — Project Progress

Status values follow `AGENTS.md`: `PASS`, `FAIL`, `PARTIAL`, `BLOCKED` (or `PENDING` for unstarted future phases).

| Phase | Name | Status | Notes |
| --- | --- | --- | --- |
| 0 | Bootstrap & Repo Setup | PASS | Repo initialized at `C:\dev\advisior` on `main`; `AGENTS.md`, workflows, `.gitignore`, `backend/.env.example`, frontend extracted and `pnpm build` verified, Windows scripts and docs created. |
| 1 | Backend Core, Config, Provenance & Health | PASS | Python 3.11 FastAPI app under `/v1`, Pydantic v2 enums/schemas, CORS (`FRONTEND_ORIGIN`), `TRUSTED_PROXY_COUNT` rate limiter, body size cap, readable 422s, JSON logs without PII, `/health` & `/ready`. |
| 2 | Deterministic Crop Advisor & ML Pipeline | PASS | `crops.json` (8 crops, `TODO-VERIFY` + `source`), `reasons.json`, deterministic rule scoring + season exclusion + `improve[]`, `ml/train.py` + `coverage.json` + `model.joblib` (sklearn version check), 20 golden cases + unit/API tests. |
| 2.5 | External Provider Clients & Resilience Layer | PARTIAL | Built `backend/app/providers/` (`base.py`, `groq.py`, `sarvam.py`, `gnani.py`, `openmeteo.py`, `agmarknet.py`, `registry.py`) with async `httpx`, jittered idempotent retries, `Retry-After` on 429, circuit breaker, budgets, key redaction, 60s cached probes, Groq startup model validation, and unit failure tests. Live suite `PARTIAL`: Open-Meteo, Groq, Sarvam, Gnani passed; Agmarknet skipped (`DATA_GOV_IN_API_KEY` missing). |
| 3 | Weather & Sowing Windows (Open-Meteo) | PENDING | Live forecast + soil moisture integration, sowing-day calculator, explicit unavailable state. |
| 4 | Mandi Prices & MSP (data.gov.in Agmarknet) | PENDING | Live mandi rates + verified MSP tables, no price prediction. |
| 5 | Voice-First 22 Languages (Sarvam / Gnani / Groq) | PENDING | STT/TTS/Translate failover chain, zero audio/transcript persistence. |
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
- [x] Live contract tests (`test_live_providers.py`): 4 passed (Open-Meteo, Groq, Sarvam, Gnani), 1 skipped (Agmarknet awaiting `DATA_GOV_IN_API_KEY`) -> `PARTIAL`
