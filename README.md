<div align="center">

<img src="docs/media/readme/hero-banner.svg" alt="Advisior — Crop Advisor Animated Banner" width="100%" />

<br/><br/>

[![Try Live PWA](https://img.shields.io/badge/LIVE%20APP-advisior.pages.dev-0b7a43?style=for-the-badge&logo=cloudflarepages&logoColor=white)](https://advisior.pages.dev)
[![Live API Status](https://img.shields.io/badge/API%20READY-catalyst%20in%20dev-ffb000?style=for-the-badge&logo=zoho&logoColor=1b1230)](https://advisior-api-50049283067.development.catalystappsail.in/ready)
[![WhatsApp Demo](https://img.shields.io/badge/WHATSAPP-twilio%20sandbox-25D366?style=for-the-badge&logo=whatsapp&logoColor=white)](https://wa.me/14155238886?text=join%20firm-forget)
[![Gitleaks](https://img.shields.io/badge/SECRETS-0%20leaks-b8f04a?style=for-the-badge&logo=shield&logoColor=1b1230)](#-security-privacy--resilience)

[**Live Pulse**](#-live-system-pulse) · [**Features**](#-everything-built-in) · [**Walkthrough GIF**](#-see-it-in-action) · [**Share Cards**](#-dynamic-visual-sharing) · [**Architecture**](#-live-system-architecture) · [**Benchmarks**](#-verified-benchmarks-dashboard) · [**Quick Start**](#-quick-start)

</div>

---

## 💓 Live System Pulse

<div align="center">
  <img src="docs/media/readme/providers-pulse.svg" alt="Live Provider Telemetry Pulse Strip" width="100%" />
  <br/>
  <sub>Real latencies verified on <code>advisior-api</code> (Catalyst India <code>Development</code>, commit <code>19cc13a</code>, <code>2026-12-22T02:59Z</code>).</sub>
</div>

---

## ✨ Everything Built In

<div align="center">
  <img src="docs/media/readme/features-bento.svg" alt="Advisior Feature Bento Grid" width="100%" />
</div>

---

## 🎬 See It in Action

<div align="center">
  <img src="docs/media/readme/app-walkthrough.gif" alt="Advisior Interactive Mobile Walkthrough GIF" width="95%" />
  <br/>
  <sub>Real screenshots from the Kannada mobile PWA (<code>780×1688</code>) — language selection, field location, voice-first home, 4 quick questions, and honest offline mode.</sub>
</div>

---

## 🎴 Dynamic Visual Sharing

<div align="center">
  <img src="docs/media/readme/share-card-showcase.svg" alt="Dynamic 1080x1350 Share Card Showcase" width="100%" />
</div>

---

## 🛰️ Live System Architecture

<div align="center">
  <img src="docs/media/readme/architecture-live.svg" alt="Advisior Animated System Architecture" width="100%" />
</div>

> **Why Cloudflare Pages Edge Proxy?** Zoho Catalyst's `ZGS` gateway strips CORS headers on `OPTIONS` preflight requests and forwards client-supplied `X-Forwarded-For` verbatim. Routing `/v1/*`, `/health`, and `/ready` through [`frontend/functions/`](frontend/functions/) enforces strict `CSP: connect-src 'self'`, unbuffered SSE streaming, cookie stripping, and trustworthy `CF-Connecting-IP` rate limiting. See [`docs/DEPLOY_FRONTEND.md`](docs/DEPLOY_FRONTEND.md).

---

## ⚡ End-to-End Flows & Reliability

<div align="center">
  <img src="docs/media/readme/flows-live.svg" alt="Advisior 4-Step Animated Farmer Flow" width="100%" />
</div>

<br/>

<div align="center">
  <img src="docs/media/readme/startup-and-whatsapp.svg" alt="Fast-Listen Container Warm-Up and WhatsApp Security Gate" width="100%" />
</div>

---

## 📊 Verified Benchmarks Dashboard

<div align="center">
  <img src="docs/media/readme/benchmarks-live.svg" alt="Advisior Unified Animated Benchmarks Dashboard" width="100%" />
</div>

<details>
<summary><b>🔬 Detailed Evaluation Charts &amp; Honest Notes (Click to Expand)</b></summary>
<br/>

| Season-Risk Model (`LOYO` &amp; `LDGO`) | Original Report Figures |
| :---: | :---: |
| <img src="docs/report_figures/model_validation_chart.svg" alt="Model Validation Chart" width="100%"/> | [`performance_latency_chart.svg`](docs/report_figures/performance_latency_chart.svg) · [`lighthouse_scores_chart.svg`](docs/report_figures/lighthouse_scores_chart.svg) · [`ask_eval_chart.svg`](docs/report_figures/ask_eval_chart.svg) · [`voice_accuracy_chart.svg`](docs/report_figures/voice_accuracy_chart.svg) |

- **Season-Risk Model ([`docs/MODEL_CARD.md`](docs/MODEL_CARD.md)):** `hist_gradient_boosting` (`4,386` rows, `36` districts, `1997–2014`) did **not** beat both baselines in both LOYO and LDGO — kept strictly **display-only** (`applied_to_ranking=false`).
- **Full gate status ([`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md)):** Lighthouse mobile `perf=99, a11y=100, best-practices=100, seo=91`; `tsc`, `vitest`, `build`, `language scope`, `openapi types`, `no simulation` **PASS**. A consolidated single-commit re-run of `ruff`, audits, Playwright matrix, and live pytest is tracked prior to Production promotion.
- **3D Soil Cross-Section:** Deliberately removed by owner decision (`2026-12-20`); replaced by accessible soil-data panels.

</details>

---

## 🟢 Deployment Status

| Layer | Target / URL | Status | Details |
| :--- | :--- | :---: | :--- |
| **Frontend PWA** | [`https://advisior.pages.dev`](https://advisior.pages.dev) | 🟢 Live | React 19 + Vite 8 + Cloudflare Pages Functions (`CSP: connect-src 'self'`), dynamic `1080×1350` Share PNG |
| **Backend API** | [`advisior-api` (Catalyst IN Dev)](https://advisior-api-50049283067.development.catalystappsail.in/ready) | 🟢 Live | `linux/amd64` container (`19cc13a`, `1024 MB` RAM / `1024 MB` Disk / Port `9000`), `app.bootstrap` |
| **Persistent Store** | Zoho Catalyst Data Store (`dc=in`) | 🟢 Live | **12/12 tables verified** (`catalyst_datastore_ok`), `POST /v1/feedback` → `stored: true`, `GET /v1/stats` → `200` |
| **WhatsApp Channel** | Twilio Sandbox (`+1 415 523 8886`) | 🟡 Demo | Opt-in `WHATSAPP_ALLOW_SANDBOX_IN_PROD=true` on Dev (`0` warnings, `403` bad sig, `404` bad card). **50 msgs/day · 72h join.** |
| **Catalyst Production** | Not yet promoted | ⏳ Pending | Needs approved WhatsApp sender, Production Data Store tables & real Indian SHC scan |

---

## 🌾 5 Languages · 8 Crops

| Code | Language | Font Package |
| :---: | :--- | :--- |
| `en` | English | `@fontsource/anek-latin` |
| `kn` | ಕನ್ನಡ (Kannada) | `@fontsource/anek-kannada` |
| `hi` | हिन्दी (Hindi) | `@fontsource/anek-devanagari` |
| `te` | తెలుగు (Telugu) | `@fontsource/anek-telugu` |
| `ta` | தமிழ் (Tamil) | `@fontsource/anek-tamil` |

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

## 🔐 Security, Privacy & Resilience

- **Zero secret leaks:** `zricethezav/gitleaks` scanned exported container `/app` (`8.28 MB`) → **`0` leaks**; `scripts/check_secrets.py` guards tracked files + full git history.
- **Webhook & card verification:** Constant-time `X-Twilio-Signature` (HMAC-SHA1 against configured base URL) + Meta `X-Hub-Signature-256`; stateless HMAC card URLs (`≥32` chars, secret rotation); exact full-path regex rate-limit exemption (`/v1/whatsapp/card/<token>.png`).
- **Edge & cost controls:** Strict `CSP: connect-src 'self'`, `Set-Cookie` stripped, `CF-Connecting-IP` overwrite, expensive limiter (`10/min`), UTC-day provider caps (`DAILY_BUDGET_*`), WhatsApp cap (`800/mo`), `25 s` max deadlines.
- **Hardened container:** Multi-stage `python:3.11-slim`, non-root `appuser`, `requirements.prod.txt` only, precompiled bytecode, redacted single-line global error logs, `DATASTORE_*` prefix avoiding AppSail reserved keywords.

---

<details>
<summary><b>🧩 Technical Reference (17 Routers · 12 Data Store Tables · Repo Tree · Editable Mermaid)</b></summary>

### Backend API Surface (17 Routers · 44 OpenAPI Endpoints)
- **Health & Meta:** `GET /health`, `GET /ready` (rules, ML, KB, DB, `persistence`, 5 providers), `GET /v1/version`, `GET /v1/flags`, `GET /v1/config/public`, `GET /v1/languages`
- **Core Agronomy:** `GET /v1/crops`, `POST /v1/recommend`, `POST /v1/soil-card/parse`
- **Live Context:** `GET /v1/weather`, `GET /v1/insights`, `GET /v1/mandi`, `POST /v1/field/ndvi` *(flagged)*
- **Voice & AI:** `POST /v1/voice/transcribe`, `POST /v1/voice/speak`, `POST /v1/ask` *(SSE)*
- **Fields & Community:** `/v1/fields/*`, `/v1/push/*`, `POST /v1/feedback`, `GET /v1/stats`, `GET /v1/share/text`, `GET /v1/kvk`
- **Channels & Review:** `GET/POST /v1/whatsapp/webhook`, `GET /v1/whatsapp/card/{token}.png` *(mounted when `WHATSAPP_ENABLED=true`)*, `/v1/review/*` *(flagged)*

### 12 Catalyst Data Store Tables (`dc=in`)
| Domain | Tables |
| :--- | :--- |
| **Field Planner** | `saved_fields`, `field_action_states`, `field_season_history` |
| **Feedback & Push** | `feedback`, `push_subscriptions` |
| **Historical Cache** | `insights_archive_cache` |
| **WhatsApp State (Zero-PII)** | `whatsapp_sessions` *(salted hash)*, `whatsapp_seen_messages`, `whatsapp_outbound_usage` |
| **Expert Review** | `expert_review_items`, `expert_review_audit`, `expert_review_signoff` |

### Repository Tree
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

### Editable Text Sequence Diagram (Accessibility / Source)
```mermaid
sequenceDiagram
    actor F as Farmer
    participant PWA as advisior.pages.dev
    participant API as Catalyst AppSail
    participant DS as Catalyst Data Store
    F->>PWA: Voice / 4 Qs (+ Soil Card / Pin)
    PWA->>API: POST /v1/recommend + /v1/weather + /v1/insights
    API->>DS: Cache archive & persist non-PII state
    API-->>PWA: Top 3 Crops + Live Data + Citations
    PWA-->>F: 1080×1350 Visual Share Card + App Link
```

</details>

---

## 🚀 Quick Start

```powershell
# 1. Clone & configure keys locally (outside OneDrive)
git clone https://github.com/Sameer8549/advisior.git C:\dev\advisior
cd C:\dev\advisior
Copy-Item backend\.env.example backend\.env   # add SARVAM, GNANI, GROQ, DATA_GOV_IN keys
powershell -ExecutionPolicy Bypass -File scripts/setup_windows.ps1

# 2. Run frontend + backend together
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

## 📚 Documentation Index

- **Deploy & Ops:** [`DEPLOYED.md`](docs/DEPLOYED.md) · [`DEPLOY.md`](docs/DEPLOY.md) · [`DEPLOY_FRONTEND.md`](docs/DEPLOY_FRONTEND.md) · [`CATALYST_DATASTORE.md`](docs/CATALYST_DATASTORE.md) · [`PRE_DEPLOY_CHECKLIST.md`](docs/PRE_DEPLOY_CHECKLIST.md) · [`SLO.md`](docs/SLO.md) · [`RUN_ON_LAPTOP.md`](docs/RUN_ON_LAPTOP.md)
- **Product & Channels:** [`FEATURES.md`](docs/FEATURES.md) · [`PROVIDERS.md`](docs/PROVIDERS.md) · [`WHATSAPP.md`](docs/WHATSAPP.md) · [`WHATSAPP_TEST.md`](docs/WHATSAPP_TEST.md) · [`SATELLITE_SPIKE.md`](docs/SATELLITE_SPIKE.md) · [`PHONE_TESTING.md`](docs/PHONE_TESTING.md)
- **Quality & ML:** [`TEST_RESULTS.md`](docs/TEST_RESULTS.md) · [`MODEL_CARD.md`](docs/MODEL_CARD.md) · [`ASK_EVAL.md`](docs/ASK_EVAL.md) · [`VOICE_REPORT.md`](docs/VOICE_REPORT.md) · [`DATA_SOURCES.md`](docs/DATA_SOURCES.md) · [`SIMULATION_AUDIT.md`](docs/SIMULATION_AUDIT.md) · [`KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md)
- **Ethics & Academic Report:** [`ETHICS_AND_LIMITATIONS.md`](docs/ETHICS_AND_LIMITATIONS.md) · [`LICENSES.md`](docs/LICENSES.md) · [`USER_STUDY.md`](docs/USER_STUDY.md) · [`REPORT_NOTES.md`](docs/REPORT_NOTES.md) · [`DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)

<br/>

<div align="center">
  <img src="docs/media/readme/footer-wave.svg" alt="Advisior Animated Wave Footer" width="100%" />
</div>
