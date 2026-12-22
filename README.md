<div align="center">

<img src="docs/media/readme/hero-banner.svg" alt="Advisior — Crop Advisor Animated Banner" width="100%" />

<br/><br/>

[![Try Live PWA](https://img.shields.io/badge/LIVE%20APP-advisior.pages.dev-0b7a43?style=for-the-badge&logo=cloudflarepages&logoColor=white)](https://advisior.pages.dev)
[![Live API Health](https://img.shields.io/badge/API%20STATUS-catalyst%20in%20ready-ffb000?style=for-the-badge&logo=zoho&logoColor=1b1230)](https://advisior-api-50049283067.development.catalystappsail.in/ready)
[![Gitleaks](https://img.shields.io/badge/SECRETS-0%20leaks-b8f04a?style=for-the-badge&logo=shield&logoColor=1b1230)](#security-privacy--resilience)
[![Languages](https://img.shields.io/badge/LANGUAGES-5%20indic%20+%20en-3a2fd8?style=for-the-badge)](#supported-languages--crops)

[**App Walkthrough**](#-see-it-in-action) · [**Live Architecture**](#-live-system-architecture) · [**How It Works**](#-how-advisior-works) · [**Benchmarks**](#-real-benchmarks--evaluation) · [**Quick Start**](#-quick-start) · [**Docs**](#-documentation-index)

</div>

---

## 👋 What is Advisior in 10 Seconds?

Indian farmers shouldn't have to guess crops from generic AI chatbots. **Advisior** is a **voice-first mobile web app & WhatsApp advisor** in **5 Indian languages** (`English`, `ಕನ್ನಡ`, `हिन्दी`, `తెలుగు`, `தமிழ்`) that combines:

- **Deterministic crop ranking** across 8 crops — *transparent rules, never LLM guessing*
- **Live weather, 30-year rainfall, Agmarknet mandi prices & MSP** — *real data with timestamps, or honest "unavailable"*
- **In-memory Soil Health Card OCR** & **grounded Ask-the-Advisor AI** — *refuses dosing, medical, legal, loan & price predictions*
- **Dynamic `1080×1350` shareable PNG cards** & **WhatsApp Bot** — *zero audio, photos, or phone numbers stored*

---

## 🎬 See It in Action

<div align="center">
  <img src="docs/media/readme/app-walkthrough.gif" alt="Advisior Interactive Phone Walkthrough GIF" width="94%" />
  <br/>
  <sub>Real screenshots from the Kannada mobile PWA (<code>780×1688</code>) — language selection, field location, voice-first home, 4 quick questions, and honest offline mode.</sub>
</div>

---

## 🛰️ Live System Architecture

<div align="center">
  <img src="docs/media/readme/architecture-live.svg" alt="Advisior Animated Live System Architecture" width="100%" />
</div>

> **Why Cloudflare Pages Edge Proxy?** Zoho Catalyst's `ZGS` gateway strips CORS headers on `OPTIONS` preflight requests and forwards client-supplied `X-Forwarded-For` verbatim. Proxying `/v1/*`, `/health`, and `/ready` through [`frontend/functions/`](frontend/functions/) enables strict `CSP: connect-src 'self'`, unbuffered SSE streaming, cookie stripping, and trustworthy `CF-Connecting-IP` rate limiting. See [`docs/DEPLOY_FRONTEND.md`](docs/DEPLOY_FRONTEND.md).

---

## ⚡ How Advisior Works

<div align="center">
  <img src="docs/media/readme/flows-live.svg" alt="Advisior 4-Step Animated Farmer Flow" width="100%" />
</div>

<br/>

<div align="center">
  <img src="docs/media/readme/startup-and-whatsapp.svg" alt="Fast-Listen Container Warm-Up and WhatsApp Security Pipeline" width="100%" />
</div>

---

## 🟢 Live Deployment Status

> **Environment:** Currently live on **Zoho Catalyst AppSail India (`Development`)** powering **`https://advisior.pages.dev`**. Catalyst **Production** promotion is intentionally pending an approved WhatsApp sender, Production Data Store tables, and a real anonymized Indian Soil Health Card scan check.

| Layer | Live Endpoint / Target | Status | Verified Proof |
| :--- | :--- | :---: | :--- |
| **Frontend PWA** | [`https://advisior.pages.dev`](https://advisior.pages.dev) | 🟢 Live | React 19 + Vite 8 + Cloudflare Pages Functions (`CSP: connect-src 'self'`), dynamic `1080×1350` Share PNG |
| **Backend API** | [`advisior-api` (Catalyst IN Dev)](https://advisior-api-50049283067.development.catalystappsail.in/ready) | 🟢 Live | `linux/amd64` container (`19cc13a`, `1024 MB` RAM / `1024 MB` Disk / Port `9000`), `app.bootstrap` |
| **Persistent Store** | Zoho Catalyst Data Store (`dc=in`) | 🟢 Live | **12/12 tables verified** (`catalyst_datastore_ok`), `POST /v1/feedback` → `stored: true`, `GET /v1/stats` → `200` |
| **Live Providers** | Sarvam · Gnani · Groq · Open-Meteo · Agmarknet | 🟢 5/5 OK | Verified in `/ready`: `242 ms` · `93 ms` · `276 ms` (11 models) · `603 ms` · `872 ms` |
| **WhatsApp Channel** | Twilio Sandbox (`+1 415 523 8886`) | 🟡 Demo | Opt-in `WHATSAPP_ALLOW_SANDBOX_IN_PROD=true` on Dev (`0` warnings, `403` bad sig, `404` bad card). **50 msgs/day · 72h join.** |

---

## 📊 Real Benchmarks & Evaluation

Every chart below is generated from verified repository runs — **no synthetic or hand-edited numbers**.

| Latency & SLO | Mobile Lighthouse |
| :---: | :---: |
| <img src="docs/report_figures/performance_latency_chart.svg" alt="Performance Latency Chart" width="100%"/> | <img src="docs/report_figures/lighthouse_scores_chart.svg" alt="Lighthouse Scores Chart" width="100%"/> |

| Ask-the-Advisor Evaluation | Voice Accuracy (STT / TTS) |
| :---: | :---: |
| <img src="docs/report_figures/ask_eval_chart.svg" alt="Ask Evaluation Chart" width="100%"/> | <img src="docs/report_figures/voice_accuracy_chart.svg" alt="Voice Accuracy Chart" width="100%"/> |

<details>
<summary><b>📈 Season-Risk Model Validation (<code>LOYO</code> &amp; <code>LDGO</code>) &amp; Honest Notes</b></summary>
<br/>
<div align="center">
  <img src="docs/report_figures/model_validation_chart.svg" alt="Model Validation Chart" width="78%"/>
</div>

- **Live Catalyst Dev (`19cc13a`, `2026-12-22T02:59Z`):** `/ready` `200`, `35/35` golden cases (`ml_used=true`), Ask SSE `first_token=1.33–1.94 s`, `voice/speak` `522 ms`, `voice/transcribe` `233 ms`, cold start `3.65 s`.
- **Season-Risk Model ([`docs/MODEL_CARD.md`](docs/MODEL_CARD.md)):** `hist_gradient_boosting` (`4,386` rows, `36` districts, `1997–2014`) did **not** beat both baselines in both LOYO and LDGO — kept strictly **display-only** (`applied_to_ranking=false`).
- **Full verification suite ([`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md)):** Mobile Lighthouse `perf=99, a11y=100, best-practices=100, seo=91`; `tsc`, `vitest`, `build`, `language scope`, `openapi types`, `no simulation` **PASS**. A consolidated single-commit re-run of `ruff`, audits, Playwright matrix, and live pytest is tracked before final Production promotion.

</details>

---

## 🌾 Supported Languages & Crops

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

## ✨ Feature Highlights

| Feature | Status | Notes |
| :--- | :---: | :--- |
| Voice-first 5-language UX | ✅ Live | Sarvam AI primary + Gnani Vachana & Groq Whisper fallback |
| Deterministic Crop Ranking | ✅ Live | 8 crops, `35/35` golden tests, tie-aware Compare sheet |
| Live Weather, Archive & Sowing | ✅ Live | Open-Meteo split circuit breakers + single-flight caching |
| Agmarknet Mandi & MSP History | ✅ Live | Official `data.gov.in` + Income History card |
| Soil Health Card OCR | ✅ Live | In-memory extraction (`18 s` timeout, manual confirm) |
| Grounded Ask-the-Advisor (SSE) | ✅ Live | Inline `[scheme:...]` citations + strict safety refusals |
| Dynamic `1080×1350` Share Card | ✅ Live | Live CropPlant SVG, stats, Mandi/MSP, Weather, Soil Test & app link |
| My Fields Planner & Check-ins | ✅ Live | Catalyst Data Store persistence + `.ics` calendar export |
| Offline PWA & Self-Hosted Fonts | ✅ Live | Service Worker cache + offline rules (zero Google Fonts CDN) |
| WhatsApp Bot (Twilio / Meta) | 🟡 Demo | Voice notes, pin, guided Q&A, Ask, signed cards, `STOP`/`START`/delete |
| Satellite NDVI Plot Check | 🚩 Flagged | MapLibre + CDSE Sentinel-2 10 m NDVI with cloud gaps (device-only) |
| Expert Review Workbench | 🚩 Flagged | Token-gated review, audit trail, sign-off records |
| Web Push Reminders | 🚩 Flagged | Requires VAPID keys + verified persistent store |
| 3D Soil Cross-Section | ⛔ Removed | Removed by owner decision (`2026-12-20`); replaced by data panels |

---

## 🔐 Security, Privacy & Resilience

- **Zero secret leaks:** `zricethezav/gitleaks` scanned exported container `/app` (`8.28 MB`) → **`0` leaks**; `scripts/check_secrets.py` guards tracked files + full git history.
- **Webhook & card verification:** Constant-time `X-Twilio-Signature` (HMAC-SHA1 against configured base URL, never headers) + Meta `X-Hub-Signature-256`; stateless HMAC card URLs (`≥32` chars, secret rotation); exact full-path regex rate-limit exemption (`/v1/whatsapp/card/<token>.png`).
- **Edge & cost controls:** Strict `CSP: connect-src 'self'`, `Set-Cookie` stripped, `CF-Connecting-IP` overwrite, expensive endpoint limiter (`10/min`), UTC-day provider budgets (`DAILY_BUDGET_*`), WhatsApp monthly cap (`800/mo`), `25 s` max deadlines.
- **Hardened container:** Multi-stage `python:3.11-slim`, non-root `appuser`, `requirements.prod.txt` only, precompiled bytecode, redacted single-line global error logs, `DATASTORE_*` prefix avoiding AppSail reserved keywords.

---

<details>
<summary><b>🧩 Technical Reference (API Routes · 12 Data Store Tables · Repo Tree · Mermaid Source)</b></summary>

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

### Editable Text Sequence Diagram (Accessibility / Fallback)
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

| Verification Script | What It Guarantees |
| :--- | :--- |
| `scripts/check_no_simulation.py` | Zero mock patterns; frontend API paths match OpenAPI (44 routes) |
| `scripts/check_language_scope.py` | Strict 5-language scope (`en`, `kn`, `hi`, `te`, `ta`) |
| `scripts/check_secrets.py` | Zero `.env` files or key leaks across files & full git history |
| `scripts/verify_catalyst_datastore.py` | Live smoke test of all 12 Catalyst Data Store tables + CRUD round-trip |

---

## 📚 Documentation Index

- **Deploy & Ops:** [`DEPLOYED.md`](docs/DEPLOYED.md) · [`DEPLOY.md`](docs/DEPLOY.md) · [`DEPLOY_FRONTEND.md`](docs/DEPLOY_FRONTEND.md) · [`CATALYST_DATASTORE.md`](docs/CATALYST_DATASTORE.md) · [`PRE_DEPLOY_CHECKLIST.md`](docs/PRE_DEPLOY_CHECKLIST.md) · [`SLO.md`](docs/SLO.md) · [`RUN_ON_LAPTOP.md`](docs/RUN_ON_LAPTOP.md)
- **Product & Channels:** [`FEATURES.md`](docs/FEATURES.md) · [`PROVIDERS.md`](docs/PROVIDERS.md) · [`WHATSAPP.md`](docs/WHATSAPP.md) · [`WHATSAPP_TEST.md`](docs/WHATSAPP_TEST.md) · [`SATELLITE_SPIKE.md`](docs/SATELLITE_SPIKE.md) · [`PHONE_TESTING.md`](docs/PHONE_TESTING.md)
- **Quality & ML:** [`TEST_RESULTS.md`](docs/TEST_RESULTS.md) · [`MODEL_CARD.md`](docs/MODEL_CARD.md) · [`ASK_EVAL.md`](docs/ASK_EVAL.md) · [`VOICE_REPORT.md`](docs/VOICE_REPORT.md) · [`DATA_SOURCES.md`](docs/DATA_SOURCES.md) · [`SIMULATION_AUDIT.md`](docs/SIMULATION_AUDIT.md) · [`KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md)
- **Ethics & Academic Report:** [`ETHICS_AND_LIMITATIONS.md`](docs/ETHICS_AND_LIMITATIONS.md) · [`LICENSES.md`](docs/LICENSES.md) · [`USER_STUDY.md`](docs/USER_STUDY.md) · [`REPORT_NOTES.md`](docs/REPORT_NOTES.md) · [`DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md)

---

## ⚠️ Honest Limitations & Attribution

- **Informational estimates only:** Always verify sowing, market, and scheme decisions with your nearest **ICAR Krishi Vigyan Kendra (KVK)**.
- **Before Catalyst Production promotion:** Replace Twilio Sandbox demo with an approved WhatsApp sender, replicate the 12 Data Store tables in `Production`, test a real anonymized Indian Soil Health Card (`kg/ha`), and run one consolidated `scripts/collect_results.py` pass.
- **Built at HKBK College of Engineering, Bengaluru (ISE)** · Data licenses & attributions in [`docs/LICENSES.md`](docs/LICENSES.md) and [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).
