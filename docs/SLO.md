# Error & Latency Budget (SLOs)

These budgets govern Advisior's reliability, alerting, and load-test pass/fail gates.

## 1. Per-Endpoint Latency & Error Targets

| Endpoint | p50 Target | p95 Target | p99 Target | Max 5xx Rate | Timeout | Degraded Fallback |
| --- | --- | --- | --- | --- | --- | --- |
| `GET /health` | `< 10 ms` | `< 25 ms` | `< 50 ms` | `< 0.1%` | `2 s` | None (process liveness) |
| `GET /v1/version`, `GET /v1/flags` | `< 15 ms` | `< 50 ms` | `< 100 ms` | `< 0.1%` | `2 s` | Frontend keeps new flags `false` |
| `POST /v1/recommend` | `< 25 ms` | `< 80 ms` | `< 150 ms` | `< 0.2%` | `5 s` | Offline `recommendCropsOffline()` parity |
| `GET /v1/insights` *(warm cache)* | `< 250 ms` | `< 1,200 ms` | `< 1,500 ms` | `< 1.0%` | `10 s` | Independent blocks render partial data |
| `GET /v1/weather` / `/v1/mandi/prices` | `< 350 ms` | `< 1,500 ms` | `< 3,000 ms` | `< 1.0%` | `15 s` | Explicit `"unavailable"` state (never fake data) |
| `POST /v1/ask` *(SSE)* | TTFT `< 1.8 s` | TTFT `< 3.0 s` | Total `< 20.0 s` | `< 2.0%` | `20 s` | Sources-only extractive answer + KCC `1800-180-1551` |
| `POST /v1/voice/transcribe` | `< 1.2 s` | `< 3.5 s` | `< 6.0 s` | `< 2.0%` | `15 s` | Sarvam → Gnani → Groq Whisper → `{fallback: "tiles"}` |

## 2. Monthly Availability & Error Budget

- **Core deterministic API (`/health`, `/v1/recommend`, `/v1/flags`, `/v1/version`):** `99.9%` availability (`43.8 min/month` error budget).
- **External-provider-backed endpoints (`/v1/insights`, `/v1/weather`, `/v1/mandi/prices`, `/v1/ask`, `/v1/voice/*`):** `99.0%` availability (`7.2 h/month` error budget), protected by circuit breakers, `Retry-After` backoff, and honest partial/unavailable UI states.
- **Burn-rate alert thresholds:**
  - **Page / freeze feature releases:** `> 14x` budget burn over 1 hour **or** `> 6x` over 6 hours.
  - **Warning / investigate:** `> 3x` budget burn over 24 hours.

## 3. Graceful Degradation Matrix

- **Open-Meteo down:** `/v1/weather` returns `"unavailable"`; `/v1/insights` omits live weather block while keeping static yield/MSP; `/v1/recommend` unaffected (`200`).
- **Agmarknet down:** `/v1/mandi/prices` returns `"unavailable"`; MSP reference & ranking unaffected (`200`).
- **Groq down / 429:** `/v1/ask` serves extractive cited answer from BM25 KB + KCC `1800-180-1551`.
- **Sarvam down:** `/v1/voice/transcribe` fails over to Gnani → Groq Whisper → `{fallback: "tiles"}`; `/v1/soil-card/parse` returns `{fallback: "manual"}`.
- **Gnani down:** Voice pipeline continues via Sarvam or Groq Whisper.
- **All external providers down simultaneously:** `/health`, `/v1/version`, `/v1/flags`, and `/v1/recommend` remain `200 OK`.

## 4. Observed Local Benchmark (`scripts/run_load_test.py`, `2026-12-19`)

50 concurrent users, `6.0 s`, mocked external providers (zero live quota burn), `770` total requests (`128.33 RPS`), **`0` HTTP 5xx errors**:

| Endpoint | Requests | Errors (5xx) | p50 (ms) | p95 (ms) | p99 (ms) |
| --- | --- | --- | --- | --- | --- |
| `POST /v1/recommend` | `298` | `0` (`0.0%`) | `4.79` | `8.41` | `16.27` |
| `GET /v1/insights` *(mixed degraded)* | `186` | `0` (`0.0%`) | `359.27` | `903.43` | `1750.18` |
| `POST /v1/ask` *(extractive fallback)* | `166` | `0` (`0.0%`) | `469.50` | `887.35` | `1189.94` |
| `POST /v1/voice/transcribe` *(tiles fallback)* | `120` | `0` (`0.0%`) | `4.45` | `6.87` | `10.50` |

> Note: `GET /v1/insights` p99 (`1750.18 ms`) exceeded the warm-cache target (`1500 ms`) under 50-user cold single-process load; all other endpoints stayed comfortably within budget. External-provider latencies must be tracked separately via `nightly-live.yml` and `/ready` probes.
