# WhatsApp Live Test Script & Record (`docs/WHATSAPP_TEST.md`)

> **Status:** Automated tests pass in `backend/tests/test_whatsapp.py` (`GET /v1/config/public`, Twilio signature pinning to `WHATSAPP_PUBLIC_BASE_URL`, stateless HMAC-signed card URLs across restarts, production persistence guard for Twilio + Meta, status-callback fast ack, 5 MB image cap, policy non-retry, 5-lang sandbox join notes).
> **Demo vs Production:** **Twilio WhatsApp Sandbox is DEMO ONLY** (72-hour membership; production requires an approved sender + Meta Business Verification). Meta's test WABA currently returns `131031 Business Account locked` until Business Verification completes.

## 1. Setup Before Live Demo Session (Twilio Sandbox)

Set these variables locally in gitignored `backend/.env.whatsapp.local` (never commit or print secrets):
```dotenv
WHATSAPP_ENABLED=true
WHATSAPP_PROVIDER=twilio
WHATSAPP_SANDBOX=true
WHATSAPP_PUBLIC_NUMBER=<digits only from your Twilio Sandbox number, no +>
WHATSAPP_SANDBOX_JOIN_PHRASE=<your exact "join word-word" phrase from Twilio Console>
WHATSAPP_PUBLIC_BASE_URL=https://<host>.trycloudflare.com
WHATSAPP_MEDIA_SIGNING_SECRET=<random 32-byte hex>
WHATSAPP_SEND_IMAGES=true
WHATSAPP_SEND_VOICE_REPLIES=false
```

1. Set in `backend/.env` (never commit or print values):
   ```dotenv
   WHATSAPP_ENABLED=true
   WHATSAPP_PROVIDER=meta
   WHATSAPP_META_APP_SECRET=<from Meta App Basic Settings>
   WHATSAPP_META_ACCESS_TOKEN=<from Meta WhatsApp API Setup>
   WHATSAPP_META_PHONE_NUMBER_ID=<from Meta WhatsApp API Setup>
   WHATSAPP_META_VERIFY_TOKEN=<random string>
   WHATSAPP_HASH_SALT=<random 32-byte hex>
   WHATSAPP_PUBLIC_NUMBER=<your test/business digits, no +>
   WHATSAPP_MONTHLY_MESSAGE_CAP=800
   WHATSAPP_SEND_VOICE_REPLIES=false
   ```
2. Start backend locally on `127.0.0.1:8000`.
3. Start webhook-only tunnel:
   ```powershell
   node scripts/wa_tunnel.mjs
   ```
4. Follow the printed Meta App Dashboard steps: set **Callback URL** (`https://<host>.trycloudflare.com/v1/whatsapp/webhook`), **Verify token**, click **Verify and save**, and subscribe ONLY to **`messages`**.

## 2. Short Phone Test Script (Twilio Sandbox = DEMO ONLY)

| Step | Send / Do | Expected reply | Backend log line to look for | Live status |
| ---: | --- | --- | --- | --- |
| 1 | `join <your-two-words>` | Twilio confirms sandbox membership (valid 72 h) | *(Handled by Twilio Sandbox; no backend line)* | `PENDING` |
| 2 | `hi` | Welcome + privacy notice + **sandbox 72 h note** + 2 PNG cards (`1. Start`, `2. Stop`) | `POST /v1/whatsapp/webhook 200 OK` + `Twilio send accepted: status=201` | `PENDING` |
| 3 | Send `1` (Start) | 5 individual language PNG cards (`English`–`Tamil`) | `WhatsApp outbound usage ... kind=image` + `Twilio send accepted` | `PENDING` |
| 4 | Pick `1` (English) or `2` (Kannada) | Menu header + 3 PNG cards (`Find My Crop`, `Ask a Question`, `Change Language`) | `Twilio send accepted: status=201 has_media=True` | `PENDING` |
| 5 | Send `1` (Find my crop) → answer Q1–Q4 | Individual illustrated cards for Soil (1–6), Season (1–3), Rain (1–3), Water (1–5) → **Top 3 botanical crop posters** + KCC `1800-180-1551` | `GET /v1/whatsapp/card/...png 200 OK` + `Twilio send accepted` | `PENDING` |
| 6 | Free question: `What is PM-KISAN?` | Grounded answer with official sources | `POST /v1/whatsapp/webhook 200 OK` + `Twilio send accepted` | `PENDING` |
| 7 | Voice note in **Kannada** (`kn`, < 15 s) | Confirmation prompt (`I heard: ... Is this right?` Yes/No) before acting | `POST /v1/whatsapp/webhook 200 OK` (no transcript or audio logged) | `PENDING` |
| 8 | Voice note in **Hindi** (`hi`, < 15 s) | Confirmation prompt (`Yes`/`No`) before acting | `POST /v1/whatsapp/webhook 200 OK` (no transcript or audio logged) | `PENDING` |
| 9 | Share **Current Location** | Open-Meteo 7-day forecast + outlook + mandi status | `POST /v1/whatsapp/webhook 200 OK` + `Twilio send accepted` | `PENDING` |
| 10 | `STOP`, then `hello` | Opt-out confirmation; complete silence on `hello` | Second message produces zero `Twilio send accepted` | `PENDING` |
| 11 | `START` | Re-opts in and opens language picker | `Twilio send accepted: status=201` | `PENDING` |
| 12 | `delete my data` | Session wiped confirmation (if opted out, only minimal opt-out flag kept until `START`) | `Twilio send accepted` | `PENDING` |

## 3. Security & Resilience Verification Checks

1. **Wrong signature returns `403`:**
   ```bash
   curl -i -X POST https://<your-tunnel>.trycloudflare.com/v1/whatsapp/webhook \
     -H "Content-Type: application/x-www-form-urlencoded" \
     -H "X-Twilio-Signature: badsignature" \
     -d "MessageSid=SM_BAD_1&From=whatsapp%3A%2B919000000000&Body=hi"
   ```
   Expected: `HTTP/1.1 403 Forbidden` (log line: `Rejected WhatsApp webhook with invalid signature (provider=twilio).`).
2. **Backend restart between two messages (signed card URLs survive):**
   - Trigger step 5 so a crop card URL `/v1/whatsapp/card/<payload>.<sig>.png` is generated.
   - Restart the backend process keeping the same `WHATSAPP_MEDIA_SIGNING_SECRET` (or `WHATSAPP_MEDIA_SIGNING_SECRET_PREVIOUS` during rotation).
   - Fetch the same signed card URL again → expected **`200 OK`, `Content-Type: image/png`**.
3. **Monthly cap message (`WHATSAPP_MONTHLY_MESSAGE_CAP`, UTC month):**
   - Temporarily set `WHATSAPP_MONTHLY_MESSAGE_CAP=2` in a local test session and send 3 messages.
   - Expected: logs `WhatsApp monthly cap reached ...; sending notice once.`, user receives the polite limit-reached message **once**, and further outbound sends are dropped (`WhatsApp outbound dropped`).
4. **Status callbacks return `200` fast with zero processing:**
   - Log line: `Twilio delivery status: status=<sent|delivered|failed> err_code=<code|None>`.

5. **Stop `scripts/wa_session.ps1` (`Ctrl+C`) and set `WHATSAPP_ENABLED=false` immediately after testing.**

## 4. Re-Enabling After Twilio Midnight-UTC Daily Cap Reset

1. **Local demo (Twilio Sandbox — 50 outbound messages/day, 72 h join rule):**
   ```powershell
   cd C:\dev\advisior
   .\scripts\wa_session.ps1
   ```
   - Tip: set `WHATSAPP_SEND_IMAGES=false` in `backend\.env.whatsapp.local` to test full text + voice + location flows using ~1 message per turn instead of 5–6 PNG cards.
   - Paste the newly printed webhook URL into Twilio Console → Sandbox settings → **When a message comes in** (HTTP POST) → Save.
   - Run Steps 7–8 (Kannada/Hindi voice notes — redirect fix committed in `56e55be`) and Steps 10–12 (`STOP` → `hello`, `START`, `delete my data`).
2. **Production WhatsApp gate (all three required):**
   - `CatalystDataStoreAdapter` live-verified via `scripts/verify_catalyst_datastore.py` → `PERSISTENT_STORE_VERIFIED=true`
   - Approved sender (Meta Business Verification cleared from `131031` OR upgraded Twilio WhatsApp sender)
   - Dedicated `WHATSAPP_MEDIA_SIGNING_SECRET` (>= 32 chars) + webhook signature validation enabled (`WHATSAPP_PUBLIC_BASE_URL` pinned)
