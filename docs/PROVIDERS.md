# External Data & AI Providers

Per `AGENTS.md`, model IDs and API keys are read exclusively from environment variables (`backend/.env`) and provider documentation must be consulted before changing request parameters.

| Provider | Role in Advisior | Key / Config Env Vars | Official Documentation |
| --- | --- | --- | --- |
| **Sarvam AI** | Primary STT (`Saaras`), TTS (`Bulbul`), Translation (`Sarvam-Translate` / `Mayura`), and Soil Health Card Vision/OCR (`sarvam-vision`) | `SARVAM_API_KEY`, `LIVE_TEST_BUDGET_SARVAM` | https://docs.sarvam.ai/api/llms.txt |
| **Gnani AI** | Fallback STT (`Gnani Prisma` via `api.vachana.ai/stt/v3`) and TTS (`Gnani Timbre` via `api.vachana.ai/api/v1/tts/inference`) | `GNANI_API_KEY`, `LIVE_TEST_BUDGET_GNANI` | https://docs.gnani.ai/ |
| **Groq** | Fast intent extraction (`GROQ_MODEL_FAST`), grounded Ask-the-Advisor synthesis (`GROQ_MODEL_REASONING`), safety classification (`GROQ_MODEL_GUARD`), and last-resort STT (`GROQ_MODEL_STT`) | `GROQ_API_KEY`, `GROQ_MODEL_REASONING`, `GROQ_MODEL_FAST`, `GROQ_MODEL_STT`, `GROQ_MODEL_GUARD`, `LIVE_TEST_BUDGET_GROQ` | https://console.groq.com/docs |
| **Open-Meteo** | Live weather forecasts, daily precipitation, temperature, and hourly soil moisture for sowing-day guidance (no API key required) | `LIVE_TEST_BUDGET_OPEN_METEO` | https://open-meteo.com/en/docs |
| **data.gov.in (Agmarknet)** | Live daily mandi commodity prices (`resource/9ef84268-d588-465a-a308-a864a43d0070`) | `DATA_GOV_IN_API_KEY`, `LIVE_TEST_BUDGET_DATA_GOV_IN` | https://data.gov.in |

## Provenance & Failover Rules
- Every upstream response records `source` and `fetched_at` (plus `cache_age_seconds` when served from cache).
- **STT Failover Chain**: Sarvam STT -> Gnani STT -> Groq `whisper-large-v3-turbo` -> `"unavailable"` state.
- **TTS Failover Chain**: Sarvam TTS -> Gnani TTS -> `"unavailable"` (text fallback shown).
- **LLM Guardrails**: LLMs never rank crops and never output dosing, medical, legal, loan, or price-prediction advice.
