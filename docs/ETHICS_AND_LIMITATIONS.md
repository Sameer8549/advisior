# Limitations, Data Protection & Ethics

This document mirrors the in-app **Limitations & Ethics** page (`frontend/src/screens/EthicsLimitationsScreen.tsx`) across all five supported languages (`en`, `kn`, `hi`, `te`, `ta`).

---

## 1. What Advisior Does NOT Do

- **No pesticide or fertiliser dosage advice:** Advisior never calculates or recommends chemical quantities, sprays, brands, or dosing schedules. Soil Health Card advice is displayed **only verbatim from the farmer's printed card**, explicitly labelled **`"from your card"`**.
- **No medical, legal, loan, or insurance advice:** Questions in these categories are refused with a pointer to qualified local professionals and the **Kisan Call Centre (`1800-180-1551`)**.
- **No price, yield, or income predictions:** Historical mandi prices, MSP tables, and constant-rupee income bands describe **what past seasons paid**, never what a farmer will earn.
- **No LLM-controlled crop ranking:** Crop suitability is computed deterministically outside any LLM using transparent factor weights (`soil`, `season`, `rain`, `water`, optional `soil_test`).
- **Not a replacement for field experts:** Always verify sowing, seed variety, pest management, and financial decisions with your nearest **Krishi Vigyan Kendra (KVK)** or agriculture officer.
- **Language scope:** Currently supports **`en`, `kn`, `hi`, `te`, `ta` only**.
- **WhatsApp limitations:** Does not support WhatsApp Live Location (Current Location only); custom branded sender name/logo requires completed Meta Business verification.

---

## 2. Data Protection & Privacy Summary

| Data Category | How Handled | Stored? |
| --- | --- | --- |
| **Voice audio clips** | Transcribed in memory via `Sarvam → Gnani → Groq Whisper` | **No** (discarded immediately) |
| **Voice transcripts** | Used transiently to extract enum confirmation chips | **No** (never logged or saved) |
| **Soil Health Card photos** | Parsed in memory via Sarvam Vision (`< 10 MB`, `20 s` timeout) | **No** (never stored or logged) |
| **WhatsApp phone numbers** | Converted to `HMAC-SHA256(salt, normalized_e164)` | **Hashed only**; sessions expire (60 min); `STOP` wipes answers |
| **Location coordinates** | Rounded (typically `0.1°` for archive cache, `0.01°` for WhatsApp/field) | Rounded only; no continuous tracking |
| **Secrets & API keys** | Loaded only from env vars (`backend/.env` gitignored) | Redacted by `SecretRedactingFilter` |
| **Optional error reporting** | Sentry-compatible SDK disabled by default (`SENTRY_ENABLED=false`) | Strict `before_send` strips PII, cookies, bodies, audio, images |
| **Data sale / ads** | Never | **Never** |

---

## 3. Expert-Review & ML Honesty Status

- **Agronomy parameters (`TODO-VERIFY`):** Thresholds, crop tolerances, growth stage splits, soil-type mappings, MSP tables, and scheme summaries are flagged **`TODO-VERIFY`** with a cited `source` URL until reviewed by a qualified agronomist / agricultural university.
- **Current sign-off status:** **Pending human expert review.** The internal console (`/internal/review`, disabled by default behind `EXPERT_REVIEW_ENABLED=false` + `X-Review-Token`) records immutable audit logs and exports reviewed packs. The public badge **`"Reviewed by [name/institution] on [date]"`** appears in the app **only** after a verified sign-off is approved.
- **Season-risk ML model:** Validated strictly with leave-one-year-out (`LOYO`), leave-district-group-out (`LDGO`), and causal expanding-window splits (no random splits). Because the current model (`hist_gradient_boosting`) did not beat both baselines in both LOYO and LDGO (`docs/MODEL_CARD.md`), it runs **display-only** and does **not** alter crop ranking.
- **Legacy Kaggle model:** Disabled whenever a farmer provides a Soil Health Card test (`ml_used=false`) due to unverified NPK unit compatibility.

---

## 4. Plan for Real-World Pilots

1. **Stage A — Controlled Usability Study (`n = 10–20`):** Run the anonymised protocol in `docs/USER_STUDY.md` (farmers preferred; otherwise students + farming relatives) across `en`/`kn`/`hi`/`te`/`ta` to measure task completion, comprehension, trust, and SUS score.
2. **Stage B — Agronomy Sign-off:** Engage KVK / State Agricultural University reviewers to audit all `TODO-VERIFY` items via the export/import review pack (`scripts/export_review_pack.py` / `scripts/import_reviewed_pack.py`), bump `RULES_VERSION`, and record entries in `docs/RULES_CHANGELOG.md`.
3. **Stage C — Single-District Seasonal Pilot:** Partner with one district extension network for one kharif or rabi cycle with opt-in consent, `STOP` opt-out, zero dosing advice, and weekly qualitative feedback review.
4. **Stage D — Wider Scale Gate:** Require (i) verified persistent storage (`PERSISTENT_STORE_VERIFIED=true`), (ii) paid API quotas & Open-Meteo commercial licensing compliance (`docs/LICENSES.md`), (iii) security review & GitHub branch protection enabled (`docs/BRANCH_PROTECTION.md`), and (iv) signed-off regional agronomy rules.
