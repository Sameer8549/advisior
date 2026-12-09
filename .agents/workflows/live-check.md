---
description: Run live provider integration tests within per-provider request budgets
---

# Live Check Workflow

Follow `AGENTS.md` strictly throughout this workflow.

1. Verify `backend/.env` exists and check which provider keys (`SARVAM_API_KEY`, `GNANI_API_KEY`, `GROQ_API_KEY`, `DATA_GOV_IN_API_KEY`) are `SET` vs `MISSING` **without printing any key values**.
2. Read the per-provider live test budgets from `backend/.env` (or defaults in `backend/.env.example`):
   - `LIVE_TEST_BUDGET_SARVAM`
   - `LIVE_TEST_BUDGET_GNANI`
   - `LIVE_TEST_BUDGET_GROQ`
   - `LIVE_TEST_BUDGET_DATA_GOV_IN`
   - `LIVE_TEST_BUDGET_OPEN_METEO`
3. Before calling any provider API, verify parameters against current docs (`https://docs.sarvam.ai/api/llms.txt`, `https://docs.gnani.ai/`, `https://console.groq.com/docs`).
4. Run the live pytest suite using `backend/.venv`:
   ```powershell
   & "backend\.venv\Scripts\python.exe" -m pytest backend/tests -m live -v
   ```
   Ensure tests enforce the per-provider call budgets and never log audio, images, transcripts, or API keys.
5. Report status strictly using `PASS`, `FAIL`, `PARTIAL`, or `BLOCKED`:
   - If **any** live test was skipped (e.g., due to missing key or budget guard), report `PARTIAL` (never `PASS`).
   - Run `scripts/collect_results.py` when updating `docs/TEST_RESULTS.md` for official reporting.
