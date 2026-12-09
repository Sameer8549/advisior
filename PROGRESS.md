# Advisior (Crop Advisor) — Project Progress

Status values follow `AGENTS.md`: `PASS`, `FAIL`, `PARTIAL`, `BLOCKED` (or `PENDING` for unstarted future phases).

| Phase | Name | Status | Notes |
| --- | --- | --- | --- |
| 0 | Bootstrap & Repo Setup | PASS | Repo initialized at `C:\dev\advisior` on `main`; `AGENTS.md`, workflows, `.gitignore`, `backend/.env.example`, frontend extracted and `pnpm build` verified, Windows scripts and docs created. |
| 1 | Backend Core, Config, Provenance & Health | PENDING | FastAPI skeleton, env validation, SQLite cache with provenance timestamps, rate-limiting & proxy headers. |
| 2 | Deterministic Crop Advisor & ML Pipeline | PENDING | `Crop_recommendation.csv` + `crops_user.csv` rules engine, why/why-not/what-if explanations, `TODO-VERIFY` agronomy audit. |
| 3 | Weather & Sowing Windows (Open-Meteo) | PENDING | Live forecast + soil moisture integration, sowing-day calculator, explicit unavailable state. |
| 4 | Mandi Prices & MSP (data.gov.in Agmarknet) | PENDING | Live mandi rates + verified MSP tables, no price prediction. |
| 5 | Voice-First 22 Languages (Sarvam / Gnani / Groq) | PENDING | STT/TTS/Translate failover chain, zero audio/transcript persistence. |
| 6 | Soil Health Card Reader (Sarvam Vision) | PENDING | Transient image OCR extraction, review/edit flow, zero image/PII logging. |
| 7 | Grounded Ask-the-Advisor & Schemes | PENDING | Guarded `GROQ_MODEL_GUARD` + `GROQ_MODEL_REASONING`, cited answers, Kisan Call Centre fallback, schemes & helpline. |
| 8 | Planner, Reminders & Offline PWA | PENDING | Crop calendar, Web Push (VAPID), service worker offline shell & cache-age banners. |
| 9 | Full End-to-End Verification & Polish | PENDING | `scripts/collect_results.py` returning `READY` (all checks `PASS`), multi-browser Playwright + Lighthouse + browser walkthrough. |

## Phase 0 Checklist
- [x] `AGENTS.md` with permanent rules
- [x] `.agents/workflows/verify-all.md` and `.agents/workflows/live-check.md`
- [x] Directory scaffold (`frontend/`, `backend/`, `ml/`, `scripts/`, `docs/`), `.gitignore`, `README.md`, `backend/.env.example`
- [x] Frontend zip extracted to `/frontend` with `.figma/` and `pnpm-lock.yaml` preserved
- [x] `pnpm install --frozen-lockfile` and `pnpm build` passed
- [x] `scripts/setup_windows.ps1`, `scripts/verify_windows.ps1`, `scripts/collect_results.py`
- [x] `PROGRESS.md`, `docs/FEATURES.md`, `docs/PROVIDERS.md`
