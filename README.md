<div align="center">

<img src="docs/media/readme/hero-banner.svg" alt="Advisior — Multilingual Crop Advisory Platform" width="100%" />

<br/><br/>

[![Live Application](https://img.shields.io/badge/LIVE%20APP-advisior.pages.dev-0b7a43?style=for-the-badge&logo=cloudflarepages&logoColor=white)](https://advisior.pages.dev)
![API Environment](https://img.shields.io/badge/API-Zoho%20Catalyst%20India%20(Development)-ffb000?style=for-the-badge&logo=zoho&logoColor=1b1230)
[![Security Scan](https://img.shields.io/badge/GITLEAKS-0%20leaks-b8f04a?style=for-the-badge&logo=shield&logoColor=1b1230)](#security-privacy-and-resilience)
[![License: MIT](https://img.shields.io/badge/LICENSE-MIT-19c7d9?style=for-the-badge)](#license)

<br/>

**API:** Zoho Catalyst India (Development) · **WhatsApp demo:** Twilio sandbox, available on request

[Telemetry](#provider-telemetry) · [Stack &amp; APIs](#technologies-and-apis) · [Capabilities](#platform-capabilities) · [Walkthrough](#application-walkthrough) · [Share Cards](#shareable-crop-summary-cards) · [Architecture](#system-architecture) · [Benchmarks](#evaluation-and-performance-benchmarks) · [Quick Start](#quick-start)

</div>

---

## Start Here

- **What it is:** A voice-first, 5-language crop advisory PWA and FastAPI backend combining deterministic crop ranking, live weather and mandi prices, Soil Health Card OCR, grounded Ask-the-Advisor Q&A, and dynamic shareable summary cards.
- **Who it is for:** Smallholder Indian farmers (plus reviewers and evaluators inspecting a transparent, zero-PII, real-data agricultural advisory architecture).
- **What is verified and what is not:** Verified locally and on Catalyst India **Development** (`12/12` Data Store tables, `5/5` live provider probes, `35/35` golden rules, Ask SSE, and Lighthouse `99/100/100/91` in the `2026-12-19` snapshot). **Not** yet promoted to Production; agronomy values remain `TODO-VERIFY` pending expert review, and the WhatsApp demo uses a Twilio sandbox (available on request).

---

## Technologies and APIs

<div align="center">
  <img src="docs/media/readme/tech-stack-logos.svg" alt="Animated Logos of Technologies, Cloud Platforms and APIs Used in Advisior" width="100%" />
</div>

---

## Provider Telemetry

<div align="center">
  <img src="docs/media/readme/providers-pulse.svg" alt="Live Provider Telemetry Strip" width="100%" />
  <br/>
  <sub>Measured on <code>advisior-api</code> (Zoho Catalyst India <code>Development</code>, commit <code>19cc13a</code>, <code>2026-12-22T02:59Z</code>).</sub>
</div>

---

## Platform Capabilities

<div align="center">
  <img src="docs/media/readme/features-bento.svg" alt="Advisior Platform Capabilities Grid" width="100%" />
</div>

---

## Application Walkthrough

<div align="center">
  <img src="docs/media/readme/app-walkthrough.gif" alt="Advisior Mobile Application Walkthrough" width="95%" />
  <br/>
  <sub>Captured from the Kannada mobile PWA (<code>780×1688</code>) — language selection, field location, voice-first home, guided questions, and offline state handling.</sub>
</div>

---

## Shareable Crop Summary Cards

<div align="center">
  <img src="docs/media/readme/share-card-showcase.svg" alt="Dynamic 1080x1350 Crop Summary Cards" width="100%" />
</div>

---

## System Architecture

<div align="center">
  <img src="docs/media/readme/architecture-live.svg" alt="Advisior Animated System Architecture" width="100%" />
</div>

> **Why Cloudflare Pages Edge Proxy?** Zoho Catalyst's `ZGS` gateway omits CORS headers on `OPTIONS` preflight requests and passes client-supplied `X-Forwarded-For` verbatim. Routing `/v1/*`, `/health`, and `/ready` through [`frontend/functions/`](frontend/functions/) enforces strict `CSP: connect-src 'self'`, unbuffered SSE streaming, upstream cookie stripping, and trustworthy `CF-Connecting-IP` rate limiting. See [`docs/DEPLOY_FRONTEND.md`](docs/DEPLOY_FRONTEND.md).

---

## Request Flows and Reliability

<div align="center">
  <img src="docs/media/readme/flows-live.svg" alt="Advisior 4-Step Request Flow" width="100%" />
</div>

<br/>

<div align="center">
  <img src="docs/media/readme/startup-and-whatsapp.svg" alt="Container Warm-Up Timeline and WhatsApp Security Gate" width="100%" />
</div>

---

## Evaluation and Performance Benchmarks

<div align="center">
  <img src="docs/media/readme/benchmarks-live.svg" alt="Advisior Performance and Evaluation Benchmarks" width="100%" />
</div>

<details>
<summary><b>Detailed Evaluation Figures and Verification Notes</b></summary>
<br/>

| Season-Risk Model (`LOYO` &amp; `LDGO`) | Original Report Figures |
| :---: | :---: |
| <img src="docs/report_figures/model_validation_chart.svg" alt="Model Validation Chart" width="100%"/> | [`performance_latency_chart.svg`](docs/report_figures/performance_latency_chart.svg) · [`lighthouse_scores_chart.svg`](docs/report_figures/lighthouse_scores_chart.svg) · [`ask_eval_chart.svg`](docs/report_figures/ask_eval_chart.svg) · [`voice_accuracy_chart.svg`](docs/report_figures/voice_accuracy_chart.svg) |

- **Season-Risk Model ([`docs/MODEL_CARD.md`](docs/MODEL_CARD.md)):** `hist_gradient_boosting` (`4,386` rows, `36` districts, `1997–2014`) did **not** beat both baselines in both LOYO and LDGO — kept strictly **display-only** (`applied_to_ranking=false`).
- **Verification suite ([`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md) — historical snapshot `2026-12-19T23:06:06+05:30`):** Mobile Lighthouse `perf=99, a11y=100, best-practices=100, seo=91`; `tsc`, `vitest`, `build`, `language scope`, `openapi types`, and `no simulation` (`44` OpenAPI endpoints) passed. Earlier `ruff`, `pip-audit`, `pnpm audit`, Playwright, and live pytest failures are recorded honestly in that historical file and require a fresh consolidated `scripts/collect_results.py` re-run before Production promotion.
- **3D Soil Cross-Section:** Removed by owner decision (`2026-12-20`); replaced by accessible soil-data panels.

</details>

---

## Deployment Status

| Layer | Target / URL | Status | Details |
| :--- | :--- | :---: | :--- |
| **Frontend PWA** | [`https://advisior.pages.dev`](https://advisior.pages.dev) | Live | React 19 + Vite 8 + Cloudflare Pages Functions (`CSP: connect-src 'self'`), dynamic `1080×1350` PNG Share Card |
| **Backend API** | Zoho Catalyst India (Development) | Live | `linux/amd64` container (`19cc13a`, `1024 MB` RAM / `1024 MB` Disk / Port `9000`), `app.bootstrap` |
| **Persistent Store** | Zoho Catalyst Data Store (`dc=in`) | Live | **12/12 tables verified** (`catalyst_datastore_ok`), `POST /v1/feedback` → `stored: true`, `GET /v1/stats` → `200` |
| **WhatsApp Channel** | WhatsApp demo: Twilio sandbox, available on request | Demo | Opt-in `WHATSAPP_ALLOW_SANDBOX_IN_PROD=true` on Dev (`0` warnings, `403` bad sig, `404` bad card). 50 msgs/day cap, 72h join. |
| **Catalyst Production** | Not yet promoted | Pending | Requires approved WhatsApp sender, Production Data Store tables, and real Indian SHC scan check |

---

## Supported Languages and Crops

| Code | Language | Font Package |
| :---: | :--- | :--- |
| `en` | English | `@fontsource/anek-latin` |
| `kn` | Kannada (ಕನ್ನಡ) | `@fontsource/anek-kannada` |
| `hi` | Hindi (हिन्दी) | `@fontsource/anek-devanagari` |
| `te` | Telugu (తెలుగు) | `@fontsource/anek-telugu` |
| `ta` | Tamil (தமிழ்) | `@fontsource/anek-tamil` |

| Crop | English | Kannada | Hindi | Telugu | Tamil |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tur** | Pigeon pea | ತೊಗರಿ | अरहर | కంది | துவரை |
| **Jowar** | Sorghum | ಜೋಳ | ज्वार | సొర్ఘం | சோளம் |
| **Cotton** | Cotton | ಹತ್ತಿ | कपास | పత్తి | பருத்தி |
| **Rice** | Paddy / Rice | ಭತ್ತ | धान | వరి / బియ్యం | நெல் / அரிசி |
| **Maize** | Maize | ಮೆಕ್ಕೆಜೋಳ | मक्का | మొక్కజొన్న | சோளம் |
| **Ragi** | Finger millet | ರಾಗಿ | रागी | చిరుమణి | தினை |
| **Groundnut** | Groundnut | ಕಡಲೆಕಾಯಿ | मूंगफली | వేరుశనగ | நிலக்கடலை |
| **Sugarcane** | Sugarcane | ಕಬ್ಬು | गन्ना | చెరకు | கரும்பு |

---

## Security, Privacy and Resilience

- **Secret scanning:** `zricethezav/gitleaks` scanned exported container `/app` (`8.28 MB`) with `0` leaks; `scripts/check_secrets.py` checks tracked files and full git history.
- **Webhook and media integrity:** Constant-time `X-Twilio-Signature` (HMAC-SHA1 against configured base URL) and Meta `X-Hub-Signature-256`; stateless HMAC card URLs (`>=32` chars, secret rotation); exact full-path regex rate-limit exemption (`/v1/whatsapp/card/<token>.png`).
- **Edge and quota controls:** Strict `CSP: connect-src 'self'`, upstream `Set-Cookie` stripped, `CF-Connecting-IP` overwrite, expensive endpoint limiter (`10/min`), UTC-day provider caps (`DAILY_BUDGET_*`), WhatsApp monthly cap (`800/mo`), `25 s` max deadlines.
- **Container hardening:** Multi-stage `python:3.11-slim`, non-root `appuser`, `requirements.prod.txt` only, precompiled bytecode, redacted single-line global error logs, `DATASTORE_*` prefix avoiding AppSail reserved keywords.

---

<details>
<summary><b>Technical Reference — 17 Routers, 12 Data Store Tables, Repository Structure</b></summary>

### Backend API Surface (17 Routers · 44 OpenAPI Endpoints)
- **Health & Meta:** `GET /health`, `GET /ready`, `GET /v1/version`, `GET /v1/flags`, `GET /v1/config/public`, `GET /v1/languages`
- **Core Agronomy:** `GET /v1/crops`, `POST /v1/recommend`, `POST /v1/soil-card/parse`
- **Live Context:** `GET /v1/weather`, `GET /v1/insights`, `GET /v1/mandi`, `POST /v1/field/ndvi` *(flagged)*
- **Voice & AI:** `POST /v1/voice/transcribe`, `POST /v1/voice/speak`, `POST /v1/ask` *(SSE)*
- **Fields & Community:** `/v1/fields/*`, `/v1/push/*`, `POST /v1/feedback`, `GET /v1/stats`, `GET /v1/share/text`, `GET /v1/kvk`
- **Channels & Review:** `GET/POST /v1/whatsapp/webhook`, `GET /v1/whatsapp/card/{token}.png` *(mounted when `WHATSAPP_ENABLED=true`)*, `/v1/review/*` *(flagged)*

### Catalyst Data Store Tables (`dc=in`)
| Domain | Tables |
| :--- | :--- |
| **Field Planner** | `saved_fields`, `field_action_states`, `field_season_history` |
| **Feedback & Push** | `feedback`, `push_subscriptions` |
| **Historical Cache** | `insights_archive_cache` |
| **WhatsApp State (Zero-PII)** | `whatsapp_sessions` *(salted hash)*, `whatsapp_seen_messages`, `whatsapp_outbound_usage` |
| **Expert Review** | `expert_review_items`, `expert_review_audit`, `expert_review_signoff` |

### Repository Structure
```text
advisior/
├── backend/              # FastAPI (bootstrap.py, 17 routers, providers, services, Dockerfile)
├── frontend/             # React 19 + Vite 8 PWA, Cloudflare functions/, i18n/, e2e/
├── ml/                   # Training scripts, dataset cards, LOYO/LDGO metrics
├── scripts/              # setup, verify, check_secrets, check_no_simulation, wa_session.ps1
├── load/                 # Locust load-test profile
├── docs/                 # Architecture, deployment, spike, audit, media & report figures
├── catalyst.json         # Secret-free Catalyst AppSail config (port 9000)
└── .github/workflows/    # CI & nightly live-check workflows
```

</details>

---

## Quick Start

```powershell
# 1. Clone and configure keys locally (outside OneDrive)
git clone https://github.com/Sameer8549/advisior.git C:\dev\advisior
cd C:\dev\advisior
Copy-Item backend\.env.example backend\.env   # add SARVAM, GNANI, GROQ, DATA_GOV_IN keys
powershell -ExecutionPolicy Bypass -File scripts/setup_windows.ps1

# 2. Run frontend and backend together
cd frontend
pnpm dev:all

# 3. Deploy frontend to Cloudflare Pages (same-origin proxy)
$env:VITE_API_URL = '/'
pnpm build
npx wrangler pages deploy dist --project-name advisior --branch main

# 4. Run full verification suite
cd C:\dev\advisior
powershell -ExecutionPolicy Bypass -File scripts/verify_windows.ps1
```

---

## Documentation Index

- **Deploy & Ops:** [`DEPLOYED.md`](docs/DEPLOYED.md) · [`DEPLOY.md`](docs/DEPLOY.md) · [`DEPLOY_FRONTEND.md`](docs/DEPLOY_FRONTEND.md) · [`CATALYST_DATASTORE.md`](docs/CATALYST_DATASTORE.md) · [`PRE_DEPLOY_CHECKLIST.md`](docs/PRE_DEPLOY_CHECKLIST.md) · [`SLO.md`](docs/SLO.md) · [`RUN_ON_LAPTOP.md`](docs/RUN_ON_LAPTOP.md)
- **Product & Channels:** [`FEATURES.md`](docs/FEATURES.md) · [`PROVIDERS.md`](docs/PROVIDERS.md) · [`WHATSAPP.md`](docs/WHATSAPP.md) · [`WHATSAPP_TEST.md`](docs/WHATSAPP_TEST.md) · [`SATELLITE_SPIKE.md`](docs/SATELLITE_SPIKE.md) · [`PHONE_TESTING.md`](docs/PHONE_TESTING.md)
- **Quality & ML:** [`TEST_RESULTS.md`](docs/TEST_RESULTS.md) · [`MODEL_CARD.md`](docs/MODEL_CARD.md) · [`ASK_EVAL.md`](docs/ASK_EVAL.md) · [`VOICE_REPORT.md`](docs/VOICE_REPORT.md) · [`DATA_SOURCES.md`](docs/DATA_SOURCES.md) · [`SIMULATION_AUDIT.md`](docs/SIMULATION_AUDIT.md) · [`KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md)
- **Ethics & Report:** [`ETHICS_AND_LIMITATIONS.md`](docs/ETHICS_AND_LIMITATIONS.md) · [`LICENSES.md`](docs/LICENSES.md) · [`USER_STUDY.md`](docs/USER_STUDY.md) · [`REPORT_NOTES.md`](docs/REPORT_NOTES.md) · [`DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)

---

## License

Code is MIT licensed. Data sources and APIs keep their own terms (see [docs/LICENSES.md](docs/LICENSES.md)). Crop recommendations are decision support; agronomy values are still under expert review and this is not professional advice.

<br/>

<div align="center">
  <img src="docs/media/readme/footer-wave.svg" alt="Advisior Footer Banner" width="100%" />
</div>
