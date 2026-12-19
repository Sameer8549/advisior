# Service & Provider Status

> Generated automatically by `scripts/render_status.py` at `2026-12-19T12:43:42.085619+00:00` from `http://127.0.0.1:8000/ready` (zero secrets included).

**Overall readiness:** `READY`

## Core Components

| Component | Status | Detail |
| --- | --- | --- |
| Rules Engine | `ok` | version=`2026.12.0-todo-verify`, crops=`8` |
| Database | `ok` | ok |
| Crop ML Model | `ok` | loaded=`True`, sklearn=`1.9.1` |
| Groq Model Check | `ok` | checked=`True`, missing=`0` |

## External Providers

| Provider | Configured | Probe Status | Latency (ms) | Checked At |
| --- | --- | --- | --- | --- |
| `agmarknet` | yes | `ok` | 3063.0 | `2026-12-19T12:42:49.714479Z` |
| `gnani` | yes | `ok` | 3015.0 | `2026-12-19T12:42:49.647241Z` |
| `groq` | yes | `ok` | 3015.0 | `2026-12-19T12:42:49.650236Z` |
| `open_meteo` | yes | `ok` | 906.0 | `2026-12-19T12:42:50.224189Z` |
| `sarvam` | yes | `ok` | 2875.0 | `2026-12-19T12:42:49.501837Z` |

## Startup Warnings

- Optional key VAPID_PUBLIC_KEY is missing: Web Push reminders disabled.
- Optional key WHATSAPP_META_ACCESS_TOKEN is missing: Meta WhatsApp send disabled.
- Optional key WHATSAPP_META_PHONE_NUMBER_ID is missing: Meta WhatsApp sender missing.
