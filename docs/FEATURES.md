# Advisior (Crop Advisor) — Feature Specification

Every feature follows `AGENTS.md` (real data only, source + fetched-at provenance, deterministic crop ranking, strict privacy, and Kisan Call Centre fallback for ungrounded queries).

## 1. Crop Advisor (Why / Why-Not / What-If)
- Deterministic crop suitability ranking combining rule tables (`crops_user.csv` + verified agronomy rules) and ML scoring (`Crop_recommendation.csv`).
- Explains **why** top crops fit (soil N/P/K, pH, temperature, rainfall, sowing window).
- Explains **why-not** for rejected/lower-ranked crops (explicit limiting factors).
- Interactive **what-if** sliders/adjustments to explore changes in soil parameters, water availability, or season without altering deterministic ranking logic.
- Any unverified agronomy threshold is flagged `TODO-VERIFY` with a `source` field.

## 2. Voice-First Across 5 Languages (`en`, `kn`, `hi`, `te`, `ta`)
- Supports English, Kannada, Hindi, Telugu, and Tamil via Sarvam STT/TTS/Translate, with Gnani STT/TTS fallback and Groq Whisper last-resort STT.
- Push-to-talk / hands-free voice input and spoken audio replies tailored for low-literacy and regional-language farmers.
- Zero persistent storage or logging of raw audio or transcripts.

## 3. Speech-to-Answers Understanding
- Extracts structured farmer intent and entities (location, soil inputs, crop query, price query, scheme question) from spoken or typed regional-language queries using `GROQ_MODEL_FAST`.
- Routes deterministic lookups (weather, mandi prices, crop suitability, schemes) to real backend services rather than letting an LLM hallucinate facts.

## 4. Live Weather & Sowing Days
- Live hyperlocal forecasts and soil moisture signals from Open-Meteo (`api.open-meteo.com/v1/forecast`).
- Computes actionable sowing-day advisories and rain/heat alerts with explicit `Open-Meteo` provenance and fetched-at timestamp (or cache age).
- Displays an explicit `"unavailable"` state if the upstream weather source fails.

## 5. Mandi Prices & MSP
- Live daily mandi commodity prices from `data.gov.in` Agmarknet resource (`9ef84268-d588-465a-a308-a864a43d0070`) paired with official Minimum Support Price (MSP) reference tables (`TODO-VERIFY` until human-verified against latest CACP/MoAFW notifications).
- Shows market, commodity, min/modal/max price, arrival date, source, and fetched-at time.
- Strictly **no** price-prediction or speculative trading advice.

## 6. Soil Health Card Reader
- Extracts N, P, K, pH, EC, OC, and micronutrient readings from uploaded Soil Health Card photos using Sarvam Vision (`sarvam-vision`).
- Processes images transiently in memory and **never** stores or logs card photos or farmer PII.
- Lets the farmer review/edit extracted numbers before feeding them into the deterministic Crop Advisor.

## 7. Grounded Ask-the-Advisor
- Answers general farming questions using `GROQ_MODEL_REASONING` strictly grounded in curated/cited agricultural knowledge sources, gated by `GROQ_MODEL_GUARD` safety classification.
- Refuses pesticide/fertiliser dosing, medical, legal, loan, and price-prediction queries.
- Whenever a question cannot be answered from cited sources, refuses clearly and points to the **Kisan Call Centre (`1800-180-1551`)**.

## 8. Schemes & Helpline
- Surfaces relevant central and state farmer welfare schemes (e.g., PM-KISAN, PMFBY, KCC, Soil Health Card Scheme) with eligibility criteria, official portal links, and verification metadata (`TODO-VERIFY` + `source` for unverified details).
- Direct one-tap helpline access (Kisan Call Centre `1800-180-1551`).

## 9. Planner & Reminders
- Crop stage checklist and local/web-push sowing & weather reminders (`VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY`) respecting privacy rules.

## 10. Offline PWA
- Installable Progressive Web App with cached shell, localized UI assets, and explicit cache-age provenance banners when offline, showing `"unavailable"` for uncached live requests.
