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

## 6. Soil Health Card Reader & Soil Test Integration
- Parses uploaded Soil Health Card images (`< 10 MB`, strict `20s` timeout) via Sarvam Vision (`POST /doc-ai/v1/job/parse`) across `en`, `kn`, `hi`, `te`, and `ta` (`POST /v1/soil-card/parse`).
- Extracts `n`, `p`, `k`, `ph`, `ec`, and `organic_carbon` with Pydantic & agronomic range validation (`ph` `3-10`, plausible nutrient bounds), flagging missing or out-of-range fields as uncertain for farmer review/editing. Also supports direct manual entry of numeric steppers (pH, EC, OC) and Low/Medium/High chips (N, P, K).
- Processes images strictly **in memory** and **never** stores or logs photos or farmer PII; returns `{fallback: "manual"}` on oversize (`>= 10 MB`), unreadable images, timeout, or upstream errors.
- **Kaggle ML Unit Incompatibility Safeguard**: Kaggle's `Crop_recommendation.csv` dataset features unitless ratio distributions, whereas official Indian Soil Health Cards report macronutrients in kg/ha or qualitative ratings (Low, Medium, High). Passing SHC kg/ha values directly to the Kaggle model causes severe distortion due to uncalibrated unit mismatch. When a soil test is present with $\ge 2$ sub-factors, Advisior disables the ML adjustment entirely (`ml_used = False`) and switches deterministic agronomic weights to include the soil test score (`RULE_WEIGHT_SOIL_TEST = 0.30`, `RULE_WEIGHT_SOIL_WITH_TEST = 0.20`, `RULE_WEIGHT_SEASON_WITH_TEST = 0.25`, `RULE_WEIGHT_RAIN_WITH_TEST = 0.15`, `RULE_WEIGHT_WATER_WITH_TEST = 0.10`).
- **Fertilizer Dosage Safeguard**: Advisior **never** generates chemical fertilizer dose, quantity, or application advice. Any fertilizer recommendations displayed must be the exact printed text extracted from the farmer's Soil Health Card, explicitly labelled **`from your card`**.

## 7. Grounded Ask-the-Advisor
- Answers general farming questions using `GROQ_MODEL_REASONING` strictly grounded in curated/cited agricultural knowledge sources, gated by `GROQ_MODEL_GUARD` safety classification.
- Refuses pesticide/fertiliser dosing, medical, legal, loan, and price-prediction queries.
- Whenever a question cannot be answered from cited sources, refuses clearly and points to the **Kisan Call Centre (`1800-180-1551`)**.

## 8. Schemes, Helpline & Nearest KVK
- Surfaces relevant central farmer welfare schemes (`PM-KISAN`, `PMFBY`, `KCC`, `Soil Health Card Scheme`, `e-NAM`) with eligibility criteria, official portal links, and `TODO-VERIFY` metadata.
- Direct one-tap helpline access (Kisan Call Centre `1800-180-1551` verified via `mkisan.gov.in` / `icar.org.in`).
- **Nearest Krishi Vigyan Kendra (`GET /v1/kvk`)**: No bulk, open-licensed KVK coordinate dataset is published by ICAR or `data.gov.in`; instead of inventing locations, Advisior links directly to the official ICAR KVK Portal directory (`https://kvk.icar.gov.in/`).
- **Localized Share & Anonymous Feedback**: `GET /v1/share/text` provides localized share copy in all 5 languages while the frontend renders the share card image; `POST /v1/feedback` and `GET /v1/stats` collect aggregate-only anonymous ratings (`anonymous_id` UUID, zero PII).

## 9. Planner, Reminders & Storage Persistence
- **Crop Season Planner (`GET /v1/planner`, `POST /v1/planner/ics`)**: Combines rule-table crop sowing windows and expected harvest duration (`crops.json`, `TODO-VERIFY`) with live Open-Meteo 7-day forecast & deterministic farm-day rules, and exports downloadable RFC 5545 `.ics` calendars.
- **Storage Adapter & Catalyst Persistence Risk**: Uses `SQLiteStorageAdapter` (`StorageAdapter` ABC) for local development. Per current Zoho Catalyst docs, **Catalyst AppSail local container disk is ephemeral** (SQLite data is lost on container restart, scale, or redeploy), while persistent production storage requires **Catalyst Data Store** (`STORAGE_BACKEND=catalyst_datastore`). Because no deployed Catalyst project/credentials exist yet (`PERSISTENT_STORE_VERIFIED=false`), SQLite remains active with this data-loss risk explicitly documented and [`scripts/export_storage.py`](../scripts/export_storage.py) provided for backups.
- **Web Push Reminders (VAPID)**: Subscription storage (`POST /v1/push/subscribe`, `DELETE /v1/push/unsubscribe`, `GET /v1/push/status`) and sowing-window/rain-alert reminder dispatch are implemented behind `StorageAdapter`, **but active push dispatch stays disabled (`push_enabled: false`) until a persistent production store is verified (`PERSISTENT_STORE_VERIFIED=true`)** to prevent losing subscriber registrations across ephemeral restarts. On **iOS (16.4+)**, Safari requires the farmer to install Crop Advisor to the **Home Screen PWA** before Web Push notifications can be enabled.

## 10. Offline PWA
- Installable Progressive Web App with cached shell, localized UI assets, and explicit cache-age provenance banners when offline, showing `"unavailable"` for uncached live requests.

## 11. 3D Field Cross-Section, Real Data Overlays & Chunk Budget
- **Isolated Lazy Three.js Chunk**: Implemented in [`FieldCrossSection3D.tsx`](../frontend/src/components/soil/FieldCrossSection3D.tsx) and [`proceduralTextures.ts`](../frontend/src/components/soil/proceduralTextures.ts) using tree-shaken `three` (`OrbitControls` + `Raycaster` + `CanvasTexture` procedural grain, Vertisol black shrinkage cracks, laterite iron-manganese pebbles, quartz sand grains, alluvial silt strata), code-split strictly behind `React.lazy(...)`.
  - **Bundle Budget**: Initial app shell remains `< 180 KB` gzip (`index` entry JS + CSS), while the separate `FieldCrossSection3D-*.js` lazy chunk enforces a **`<= 180 KB` gzip** budget (measured `144.81 KB` gzip in production Vite builds), verified by Vitest ([`fieldCrossSection.test.tsx`](../frontend/src/tests/fieldCrossSection.test.tsx)).
- **Performance & Automatic 2D Fallback**: Uses on-demand `requestAnimationFrame` rendering (`0` idle frames), caps `devicePixelRatio` at `2`, disposes geometries/materials/textures on unmount, and automatically switches to [`FieldCrossSection2D.tsx`](../frontend/src/components/soil/FieldCrossSection2D.tsx) + an accessible `<table>` when WebGL is unavailable/lost, `Save-Data` is enabled, `deviceMemory <= 2 GB`, or `prefers-reduced-motion: reduce` is active.
- **API Honesty**: Displays `"Illustration. Shapes show your soil type; numbers marked as measured or forecast are real data."`; Open-Meteo depth moisture & temperature render only live/cached API values (`Unavailable` when absent), and topsoil `pH`/`N`/`P`/`K` callouts show strictly farmer-supplied soil test values or `"Typical for this soil, not measured"`.
