# WhatsApp Live Test Script & Record (`docs/WHATSAPP_TEST.md`)

> **Status:** Automated unit/security/BSUID/cap/OGG-MIME tests pass locally (`backend/tests/test_whatsapp.py`). **Live phone session is `BLOCKED`** pending Meta Cloud API test number credentials (`WHATSAPP_META_APP_SECRET`, `WHATSAPP_META_ACCESS_TOKEN`, `WHATSAPP_META_PHONE_NUMBER_ID`, `WHATSAPP_META_VERIFY_TOKEN`, `WHATSAPP_HASH_SALT`) and `cloudflared` tunnel launch.

## 1. Setup Before Live Session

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
