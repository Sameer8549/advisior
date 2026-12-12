# Known Issues & Blocked Checks (`docs/KNOWN_ISSUES.md`)

Updated: `2026-12-12`

## 1. Groq Free-Tier Daily TPD Quota Exhaustion (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`) — **BLOCKED**
- **Affected checks**:
  - `backend pytest (live)`: `tests/test_live_ask.py::test_live_ask_sowing_tomorrow_sse_grounded_and_streaming`, `tests/test_live_ask.py::test_live_ask_pm_kisan_grounded_without_degradation` (note: `test_live_ask_dosing_refusal_has_kcc` passed cleanly via `GROQ_MODEL_GUARD` fallback).
  - `playwright (chromium / firefox / webkit)`: `frontend/e2e/askAdvisor.spec.ts` (`5` live 5-language streaming assertions `[en, kn, hi, te, ta]` checking `degraded === false`).
- **Observed Upstream Error**:
  - `HTTP 429 Too Many Requests`: `Rate limit reached for model openai/gpt-oss-120b ... on tokens per day (TPD): Limit 200000, Used 199543, Requested 900. Please try again in 3m11.37s.`
  - `HTTP 429 Too Many Requests`: `Rate limit reached for model openai/gpt-oss-20b ... on tokens per day (TPD): Limit 200000, Used 199689, Requested 853. Please try again in 3m54.144s.`
- **Root Cause**:
  - Running the 75-question live Ask evaluation (`scripts/eval_ask.py`) plus multiple 3-browser live Playwright sweeps (`10` multi-turn Ask queries per browser) consumed the rolling 24-hour `200,000` TPD budget on the free Groq API key.
  - Because `AGENTS.md` forbids mocking live tests, weakening assertions, hard-coding unconfigured model IDs, or skipping tests to fake green status, these live streaming checks are marked **BLOCKED** until Groq's rolling 24h TPD window resets (or a higher-quota Groq key is provided).
- **Mitigations Implemented & Verified Locally (`test_ask.py` 20/20 PASS)**:
  - `classify_question_safety` falls back from `GROQ_MODEL_FAST` to `GROQ_MODEL_GUARD` (`openai/gpt-oss-safeguard-20b`) on HTTP `429`/`400`.
  - `_run_generation_with_fallback` falls back from `GROQ_MODEL_REASONING` to `GROQ_MODEL_FAST` with 10s cooldown tracking and caps generation `max_tokens=600` to halve pre-flight TPM/TPD reservation.
  - Under real `429` exhaustion, `POST /v1/ask` never hangs or crashes: it degrades cleanly to grounded `"Answers from sources only"` KB excerpts + citations.
- **Earlier Full Live Eval Baseline (before TPD exhaustion)**:
  - `docs/ASK_EVAL.md`: `72/75` (`96.0%`) grounded, `35/35` (`100.0%`) refusal/escalation correctness, `75/75` (`100.0%`) citation coverage across `en, kn, hi, te, ta`.

## 2. WebKit External Font DNS Hiccup (`fonts.googleapis.com`) — **Environment Flake**
- During `playwright --project=webkit` on `mobileA11yAndBaselines.spec.ts`, a transient local DNS blip produced `console.error: Failed to load resource: Could not resolve hostname` for external Google Fonts on `Save-Data` and caused `AxeBuilder` to exceed its 180s timeout while `clickEverything` (`[en, kn, hi, te, ta]`), `failuresVoiceSoilCard`, and `askAdvisor` crop-context/Retry checks passed on Chromium (`18/18`), Firefox (`16/16`), and WebKit (`clickEverything` + `failuresVoiceSoilCard` + `askAdvisor` non-TPD).
