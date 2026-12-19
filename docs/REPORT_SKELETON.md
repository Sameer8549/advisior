# Project Report — Chapter Skeleton & Literature-Gap Mapping

> Every quantitative table and figure referenced below is auto-generated from real repository outputs into [`docs/report_figures/`](report_figures/) by `scripts/generate_report_kit.py` — **do not type numbers by hand.**

## Chapter Structure

### Chapter 1 — Introduction
- Problem statement: Indian smallholder farmers face fragmented weather, soil, mandi, and scheme information across regional languages and unreliable connectivity.
- Objectives: voice-first 5-language crop advisory (`en`, `kn`, `hi`, `te`, `ta`), deterministic explainable ranking, grounded Q&A with strict safety refusals, offline PWA reliability, and honest provenance.
- Scope & non-goals (link to `docs/ETHICS_AND_LIMITATIONS.md`).

### Chapter 2 — Literature Survey & Gap Analysis
- Review existing mobile/AI agri-advisory systems (black-box LLMs, single-language UIs, cloud-only failure modes, synthetic Kaggle-only models, ungrounded chemical dosing advice).
- Embed auto-generated table: **`docs/report_figures/gap_to_feature_table.md`**.

### Chapter 3 — System Architecture & Design
- Pure-ASGI FastAPI backend, deterministic rules engine, SQLite/swappable storage adapter, Redis-free sliding caches, React 19 + Vite + Tailwind v4 PWA with Service Worker (`sw.js` `v3`).
- Embed figures: **`docs/report_figures/architecture_diagram.svg`** / **`.png`**.
- Privacy-by-design & safety architecture (zero raw audio/image storage, HMAC-hashed WhatsApp sessions, constant-time tokens, `before_send` Sentry scrubber).

### Chapter 4 — Implementation
- 4.1 Five-language voice pipeline (`Sarvam → Gnani → Groq Whisper → tiles`) & confirmation gating.
- 4.2 Soil Health Card parsing (Sarvam Vision), manual soil-test scoring & Kaggle unit-mismatch safeguard.
- 4.3 Historical insights (`/v1/insights`), Open-Meteo ERA5 archive, APY yield ingestion & SoilGrids India `0.10°` archive.
- 4.4 Season-risk ML pipeline (`/ml`) with LOYO/LDGO/causal validation & display-only gating.
- 4.5 Grounded Ask-the-Advisor (BM25 + Groq tool-calling SSE + extractive fallback + KCC `1800-180-1551`).
- 4.6 Folk-print botanical SVGs, lazy Three.js 3D soil cross-section & 2D SVG fallback.
- 4.7 WhatsApp Cloud API / Twilio Sandbox integration with per-option dynamic PNG cards.
- 4.8 CI/CD (no deploy workflows), feature flags, internal Expert Review Console & Rules Changelog.

### Chapter 5 — Evaluation & Empirical Results
- 5.1 Automated Verification & Lighthouse Budgets — embed **`docs/report_figures/lighthouse_scores_chart.png`** and `docs/TEST_RESULTS.md`.
- 5.2 Voice Accuracy & Latency Across 5 Languages — embed **`docs/report_figures/voice_accuracy_summary.md`** & **`voice_accuracy_chart.png`**.
- 5.3 Ask-the-Advisor Groundedness, Safety Refusals & Citations — embed **`docs/report_figures/ask_eval_summary.md`** & **`ask_eval_chart.png`**.
- 5.4 Season-Risk ML Validation & Honest Baseline Comparison — embed **`docs/report_figures/model_card_summary.md`** & **`model_validation_chart.png`**.
- 5.5 Resilience, Chaos Drills & 50-User Load Benchmark — embed **`docs/report_figures/performance_slo_summary.md`** & **`performance_latency_chart.png`**.
- 5.6 Real-Run Demo Recording & Screenshots — reference `docs/media/manifest.json`.
- 5.7 Reproducibility Provenance — cite `docs/report_figures/report_data_snapshot.json` (source SHA-256 hashes).

### Chapter 6 — User Study Methodology & Instrument
- Reference `docs/USER_STUDY.md`, `docs/user_study/consent_form_{en,kn,hi,te,ta}.md`, `questionnaire_{en,kn,hi,te,ta}.md`, `study_data_template.csv`, and `scripts/analyze_user_study.py`.
- Note honestly whether participant sessions have been executed yet (never populate synthetic results in the report).

### Chapter 7 — Limitations, Ethics & Real-World Pilot Plan
- Reference `docs/ETHICS_AND_LIMITATIONS.md`, `docs/LICENSES.md`, `docs/KNOWN_ISSUES.md`, and `docs/BRANCH_PROTECTION.md`.
- Discuss `TODO-VERIFY` agronomy review status, free-tier API quotas, non-commercial Open-Meteo constraints, and staged KVK pilot roadmap.

### Chapter 8 — Conclusion & Future Work
- Summary of verified deliverables vs pending external gates (human agronomist sign-off, Meta Business verification, funded live quotas, real-farmer pilot study).
- References & Data Citations (`docs/LICENSES.md`, `docs/DATA_SOURCES.md`).
