| Literature-Survey Gap | Delivered Feature (Phase) | Status | Primary Evidence |
| --- | --- | --- | --- |
| Black-box LLM recommendations | Deterministic rules + Why/Why-Not/What-If (Phase 2) | `PASS` | `backend/app/services/rules.py`, `goldenParity.test.ts` |
| English-only / low-literacy barriers | Voice-first 5 langs (`en, kn, hi, te, ta`) (Phase 5) | `PASS` | `docs/VOICE_REPORT.md` |
| No soil-lab unit safety | SHC Vision reader + manual test + Kaggle off (Phase 6) | `PASS` | `docs/FEATURES.md`, `test_soil_test.py` |
| Hallucinated advice & unsafe dosing | BM25 RAG + safety guard + KCC `1800-180-1551` (Phase 7) | `PASS` | `docs/ASK_EVAL.md`, `test_ask.py` |
| No historical context or honesty | `/v1/insights` 30y ERA5 + APY yield + SoilGrids (Phase 11) | `PASS` | `docs/DATA_SOURCES.md`, `docs/LICENSES.md` |
| Poor comprehension of soil & stages | Botanical SVGs + soil data panels (3D soil cross-section removed by owner decision on 2026-12-20; replaced by data panels) | `PARTIAL` | `plantVisuals.spec.ts`, `soilAutoDetect.test.tsx` |
| Unverified ML inflated claims | LOYO/LDGO/causal audit, display-only gate (Phase 16) | `PARTIAL` | `docs/MODEL_CARD.md`, `test_season_risk.py` |
| Cloud-only / high friction channels | Offline PWA + WhatsApp bot + PNG cards (Phase 19) | `PASS` | `docs/WHATSAPP.md`, `test_whatsapp.py` |
| Weak ops, review & reliability | CI (no deploy), flags, review console, chaos/load (Phase 20) | `PARTIAL` | `docs/SLO.md`, `docs/STATUS.md`, `test_chaos.py` |
