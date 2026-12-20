# Pre-Deploy Checklist (`docs/PRE_DEPLOY_CHECKLIST.md`)

> Every row reflects **observed status with evidence links** — nothing is pre-ticked. Updated before `v1.0.0-rc1` tag.

## 1. Hard Gate Checks

| Check | Status | Evidence / Notes |
| --- | --- | --- |
| Clean git tree on `main` & pushed | `[x]` PASS | Verified `main` == `origin/main` (`eb87a4d` before Item 2–4 edits; re-verify before tag). |
| Secret scan (`check_secrets.py`) | `[x]` PASS | `OK: secrets scan clean across tracked files and full git history (0 .env files, 0 key matches).` |
| Secret scan (`zricethezav/gitleaks` Docker) | `[x]` PASS (2 test-fixture FPs) | Scanned `58` commits (`9.61 MB`); 2 `generic-api-key` hits are dummy literals `"gnani-secret-456"` & `"groq-secret-789"` in `backend/tests/test_providers_unit.py:28-29`. Zero real secrets. |
| `scripts/collect_results.py` fresh on HEAD | `[ ]` PENDING | Previous `docs/TEST_RESULTS.md` (`2026-12-14T22:24:28+05:30`) is stale (**`NOT READY`**). |
| `ruff` check & format | `[ ]` PENDING | Re-run in Item 5 GATE. |
| `backend pytest (unit)` | `[ ]` PENDING | Re-run in Item 5 GATE. |
| `backend pytest (live)` (no unexplained skips) | `[ ]` PENDING | Root-cause in Item 5 (previously Groq free-tier TPD `429` — see `docs/KNOWN_ISSUES.md`). |
| `pip-audit` & `pnpm audit` (no high/critical) | `[ ]` PENDING | Re-run in Item 5 GATE. |
| `frontend tsc`, `vitest`, `vite build` | `[ ]` PENDING | Re-run in Item 5 GATE. |
| Playwright `chromium` & `webkit` | `[ ]` PENDING | Root-cause in Item 5 (previously Chromium timeout + WebKit DNS flake / Groq quota). |
| Lighthouse mobile `90+` | `[ ]` PENDING | Re-run in Item 5 GATE (`2026-12-14` baseline was `perf=91, a11y=100, bp=100, seo=91`). |
| `check_no_simulation.py` & `check_language_scope.py` | `[ ]` PENDING | Re-run in Item 5 GATE. |

## 2. Host-Readiness & Security

| Check | Status | Evidence / Notes |
| --- | --- | --- |
| `< 5 s` non-blocking startup warm-up | `[ ]` IMPLEMENTING | Item 2: sync `crops.json`, background ML/KB/DB/`startup_validate()` timeout (`unverified`), Ask `503 warming_up` + `Retry-After`, `/ready` warm-up statuses. |
| Request timeout `< 25 s` | `[x]` CONFIGURED | `ASK_OVERALL_TIMEOUT_SECONDS=20.0`, `PROVIDER_TIMEOUT_SECONDS=15.0`. Benchmark inside container pending. |
| `backend/.env.production.example` all flags OFF | `[ ]` IMPLEMENTING | Item 3: zero secrets, all feature flags `false`, `APP_ENV=production`. |
| WhatsApp fail-closed startup guard | `[ ]` IMPLEMENTING | Item 3: `validate_whatsapp_fail_closed()` refuses startup if `WHATSAPP_ENABLED=true` lacks credentials/signature secrets. |
| `CatalystDataStoreAdapter` | `[ ]` DEFERRED (RC1) | Deferred until Development test after Deploy 2; **blocks Production promotion**. Production config returns `stored=false` on `/v1/feedback` and `503` on `/v1/stats`. |
| Runtime-only `requirements.prod.txt` + `requirements-dev.txt` | `[ ]` IMPLEMENTING | Item 4. |
| `backend/Dockerfile` (`linux/amd64`, non-root) & `.dockerignore` | `[ ]` PENDING | Written after Item 4; **not built until GATE passes**. |
| `gitleaks` filesystem scan of built image | `[ ]` PENDING | Run after GATE passes & image builds. |
| Container smoke tests + `v1.0.0-rc1` tag + rollback tarball | `[ ]` PENDING | Run after GATE passes. |

## 3. Incomplete Earlier Phases Audited from `PROGRESS.md` (No Scope Expansion)

- **Phase 9** (`PARTIAL`): Live `test_live_ask.py` & 5-lang `askAdvisor.spec.ts` blocked by Groq TPD exhaustion (`docs/KNOWN_ISSUES.md`).
- **Phase 13 (3D soil cross-section):** 3D soil cross-section: removed by owner decision on 2026-12-20; replaced by data panels.
- **Phase 14** (`PARTIAL`): Full cross-browser Playwright sweep pending after UX overhaul.
- **Phase 15 (SoilGrids / Prompt 15):** 3D soil cross-section: removed by owner decision on 2026-12-20; replaced by data panels. SoilGrids estimate API & Breakdown data panel remain shipped; full multi-browser Playwright sweep pending.
- **Phase 16** (`PARTIAL`): Open-Meteo ML cache `37/116` districts; full cross-browser Playwright re-run pending.
- **Phase 17** (`PARTIAL`): Human gazette `TODO-VERIFY` review pack sign-off & full cross-browser Playwright sweep pending.
- **Phase 18** (`PARTIAL`): Full multi-browser `collect_results.py` sweep pending.
- **Phase 20** (`PARTIAL`): GitHub branch protection & secrets setup (`docs/BRANCH_PROTECTION.md`) and remote CI push run pending.
- **Phase 22** (`PASS` offline / `BLOCKED` live): Live CDSE Sentinel-2 NDVI API tests await `CDSE_CLIENT_ID` / `CDSE_CLIENT_SECRET`.
- **Missing standalone file noted:** `docs/REPORT_NOTES.md` does not exist in `docs/` (`docs/REPORT_SKELETON.md` and `docs/report_figures/` exist).
- **Existing docs verified present:** `docs/LICENSES.md`, `docs/DATA_SOURCES.md`, `docs/MODEL_CARD.md`, `docs/ASK_EVAL.md`, `docs/VOICE_REPORT.md`, `docs/WHATSAPP.md`.
- **Agronomy `TODO-VERIFY` review pack:** 18 review units exported via `scripts/export_review_pack.py` awaiting human agronomist sign-off before removing `TODO-VERIFY` badges.
