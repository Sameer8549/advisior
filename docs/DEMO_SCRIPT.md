# Advisior ("Crop Advisor") — 5-Minute Live Demo Script

> **Strict Rule (`AGENTS.md` §1):** **"Demo mode" with fake/mocked data is strictly forbidden.** Every value shown during the live demo must come from the real backend and real providers (or clearly labelled cache). If a provider fails during the presentation, switch to the **pre-recorded video of a real run** (`docs/media/`) — never substitute fabricated data.

---

## 1. Pre-Demo Checklist (15 Minutes Before)

### Keys & Backend Health
- [ ] Run `backend/.venv/Scripts/python.exe scripts/render_status.py --url http://127.0.0.1:8000/ready` and verify `docs/STATUS.md` shows `READY` and `ok` for `open_meteo`, `sarvam`, `gnani`, `groq`, and `agmarknet`.
- [ ] Check Groq daily token headroom (free-tier TPD limit can pause `/v1/ask` if exhausted; see `docs/KNOWN_ISSUES.md`).
- [ ] Confirm `backend/.env` is NOT shown on screen and no API keys appear in browser devtools.
- [ ] Confirm `EXPERT_REVIEW_ENABLED=false` and `SENTRY_ENABLED=false` unless intentionally demonstrating them.

### Network & Devices
- [ ] Laptop and phone connected to the same stable Wi-Fi or dedicated mobile hotspot (verify firewall allows ports `4173` and `8000`).
- [ ] Backend running on `http://0.0.0.0:8000`; frontend preview running on `http://0.0.0.0:4173` (hard-refresh phone once so `sw.js` `v3` is active).
- [ ] Phone charged (`>= 50%`), screen brightness high, Do Not Disturb **ON**, text size set to default.
- [ ] Browser **microphone permission** granted for the preview origin.
- [ ] Keep `docs/media/advisior_demo_kn.webm` open in a separate media-player tab (muted, paused at `0:00`) as the honest real-run fallback.

---

## 2. Minute-by-Minute Live Demo Flow (`0:00 – 5:00`)

| Time | Screen / Action | What to Say & Highlight | Live Source Shown |
| --- | --- | --- | --- |
| `0:00–0:40` | **Language & Kannada Voice** | Pick **ಕನ್ನಡ (Kannada)**. Tap the microphone and speak field conditions in Kannada (e.g., black soil, kharif). Highlight the **confirmation chips** — the app never applies a voice transcript silently. Tap confirm. | Sarvam `saaras:v4` STT → Sarvam Translate → Groq fast slot extractor + synonym cross-check |
| `0:40–1:15` | **Optional Soil Test** | Show the three tiles: **Scan Soil Health Card**, **Enter values**, **Skip**. Enter real card values (`pH`, `N`/`P`/`K` Low/Medium/High). Point out that **`ml_used=false`** disables the Kaggle model to avoid unit mismatch, and no fertiliser dose is ever generated. | Deterministic agronomic scoring + `data/soil_test_thresholds.json` (`TODO-VERIFY`) |
| `1:15–2:00` | **Results Screen** | Show top-3 crop tabs with botanical SVG icons, **5-furrow fit meter** (`soil`, `season`, `rain`, `water`, `soil_test`), at most 3 `/v1/insights` chips, and open **Sources** link showing friendly names, licences, `"Expert review pending"` amber pill, and live timestamps (zero internal filenames). | `/v1/recommend` + `/v1/insights` |
| `2:00–2:55` | **Breakdown & 3D Soil** | Open **Tap for breakdown**: show the factor reason + dynamic filtered trend chart, then show the **3D field cross-section** (toggle `Moisture`, `Temperature`, `Soil test`, `Roots` overlays). Read the honesty caption: *"typical for this soil, not measured"* where no lab test exists. Mention automatic 2D SVG fallback for low-memory / no-WebGL phones. | `/v1/insights` + Open-Meteo moisture/temp + SoilGrids India `0.10°` grid |
| `2:55–3:45` | **Ask the Advisor (Live Data)** | Tap **Ask about this crop** (passes crop, location, season, soil context). Ask `"Should I sow tomorrow?"` or `"What is PM-KISAN?"`. Point to incremental token streaming + citation links. Quickly show a disallowed dosing question to demonstrate refusal + **Kisan Call Centre (`1800-180-1551`)**. | `POST /v1/ask` SSE + BM25 KB + Groq + Open-Meteo tools |
| `3:45–4:20` | **Offline Moment** | Turn Airplane Mode / DevTools **Offline** ON. Show the compact **header offline dot** (zero distracting banners), stale weather timestamp inside the card, and **offline deterministic crop ranking** continuing seamlessly via `offlineRecommend.ts`. Turn network back ON. | Service Worker `crop-advisor-v3` + synced rule engine |
| `4:20–5:00` | **Today's Actions** | Return to **Home**: show a saved field's **Today** card with up to 3 deterministic weather-driven actions (Done / Snooze 1 day / Not relevant), growth stage timeline + plant visual, and morning read-aloud button. Close with ethics/limitations note (`Guidance only — not a guarantee`). | `GET /v1/field/{id}/today` + Open-Meteo 7-day forecast |

---

## 3. Fallback Plan (If a Provider Fails Live)

1. **Do NOT fabricate or mock a response.**
2. **Groq 429 / quota / timeout during Ask:** let the app's real `"Answers from sources only"` fallback render (shows real BM25 retrieved passages + KCC `1800-180-1551`), explain how degradation protects farmers, then optionally show that segment in the pre-recorded real-run video.
3. **Sarvam / Gnani voice outage:** explain the real `Sarvam → Gnani → Groq Whisper → tiles` fallback, tap tiles directly to continue the flow smoothly.
4. **Open-Meteo / Agmarknet outage:** show the honest `"unavailable"` state (never invented numbers), then switch to `docs/media/advisior_demo_kn.webm` clearly saying *"Switching to our real recorded run from [date] because [provider] is temporarily unreachable."*
5. **Total venue Wi-Fi failure:** demonstrate offline `sw.js` caching + `recommendCropsOffline()` first, then play the pre-recorded real-run video.

---

## 4. Recording & Updating the Fallback Video

```powershell
# Start backend (8000) and frontend preview (4173) first, then:
backend\.venv\Scripts\python.exe scripts\record_demo.py --locale kn
```

Outputs are written to `docs/media/` with a provenance manifest (`docs/media/manifest.json`). Never commit a run recorded with mocked providers as a live demo video.
