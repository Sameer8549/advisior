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

## 2. Short Phone Test Script

| Step | Send from your Meta test phone | Expected result | Live status |
| ---: | --- | --- | --- |
| 1 | `hi` | Opt-in privacy notice (`Start` / `Stop` buttons) | `BLOCKED` (awaiting live session) |
| 2 | Tap `Start` (or send `1`) | 5-language list (`en`, `kn`, `hi`, `te`, `ta`) | `BLOCKED` |
| 3 | Pick `English` → `Find my crop` → answer Q1–Q4 | Top 3 crops + KCC `1800-180-1551` (optional PNG card) | `BLOCKED` |
| 4 | Free question: `What is PM-KISAN?` | Grounded answer with sources | `BLOCKED` |
| 5 | Voice note in **Kannada** (`kn`, < 15 s) | Confirmation prompt (`Did you say ...?` Yes/No) before acting | `BLOCKED` |
| 6 | Voice note in **Hindi** (`hi`, < 15 s) | Confirmation prompt (`Yes`/`No`) before acting | `BLOCKED` |
| 7 | Share **Current Location** | Open-Meteo 7-day forecast + outlook + mandi status | `BLOCKED` |
| 8 | `STOP` then `hello` | Opt-out confirmation; complete silence on `hello` | `BLOCKED` |
| 9 | `START` | Re-opts in and opens language picker | `BLOCKED` |
| 10 | `delete my data` | Permanent wipe confirmation; session row removed | `BLOCKED` |

5. **Stop `wa_tunnel.mjs` (`Ctrl+C`) and set `WHATSAPP_ENABLED=false` immediately after testing.**
