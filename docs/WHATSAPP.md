# WhatsApp Integration Guide (Twilio & Meta Cloud API)

> **Status:** Code implemented behind `WHATSAPP_ENABLED=false` with **Meta Cloud API as primary provider** (Twilio optional demo adapter only). **No public webhook is registered and nothing is deployed.** Live Meta test-number verification is **`BLOCKED`** pending Meta test credentials and `cloudflared` (see [`docs/WHATSAPP_TEST.md`](WHATSAPP_TEST.md)).

Meta Cloud API details verified against `developers.facebook.com`:
- **BSUID (Business-Scoped User ID):** Format `{ISO2}.{up to 128 alnum}`; webhooks include `contacts[].user_id` and `messages[].from_user_id`. Phone numbers (`wa_id`, `from`) may be omitted for privacy-username users. Advisior keys sessions/opt-outs by `bsuid:<BSUID>` when present (else HMAC-SHA256 using `WHATSAPP_HASH_SALT`), and sends BSUID verbatim in Graph API `to`.
- **Error code `131047`:** 24-hour customer service window closed (`Re-engagement message`). Never retried for non-template replies; Advisior also checks the 24-hour window before sending.
- **Webhook reliability:** Constant-time `X-Hub-Signature-256` verification over exact raw body bytes; atomic message-ID idempotency claim; immediate `200 OK` ack (`< 3 s`) followed by async bounded processing (`<= 25 s`); bounded retry strictly for transient `429`/`5xx`/network errors; out-of-order timestamp guard.
- **Cost guard:** `WHATSAPP_MONTHLY_MESSAGE_CAP` (default `800`) tracks every outbound message per calendar month in SQLite (zero PII). At the cap it replies once with `"limit reached, please use the app"` and stops sending.
- **Privacy & commands:** `STOP`, `START`, and `"delete my data"` (permanently deletes session row) in all 5 languages (`en`, `kn`, `hi`, `te`, `ta`). Zero audio, transcripts, message text, or raw numbers stored.
- **OGG/Opus voice notes:** `voice.py` forwards actual `content_type` (`audio/ogg`) strictly in memory (zero disk writes) to Sarvam, Gnani, and Groq Whisper. Voice replies remain optional and OFF by default (`WHATSAPP_SEND_VOICE_REPLIES=false`).
- **Frontend button:** Reads `VITE_WHATSAPP_PUBLIC_NUMBER` (`WHATSAPP_PUBLIC_NUMBER`); hardcoded Twilio sandbox `14155238886` removed. Renders only when flag is ON **and** a valid public number is configured.
- **Webhook-only tunnel:** Run `node scripts/wa_tunnel.mjs` (proxies **only** `GET`/`POST /v1/whatsapp/webhook` with 1 MB body limit and 60/min rate limit, returning `404` for everything else, and spawns `cloudflared tunnel --url` pointed at the proxy — never at the backend).

---

## 1. Provider Comparison & India Pricing

| Aspect | Twilio WhatsApp Sandbox / API *(default)* | Meta WhatsApp Business Cloud API |
| --- | --- | --- |
| **Pricing model** | Twilio platform fee (~`$0.005`/msg in or out) + Meta category passthrough | Per-delivered-message (replaced conversation pricing) |
| **Free tier** | Sandbox setup free; **no free message quota** | **1,000 free service messages/month** per phone number; inbound messages free; 72 h free window from Click-to-WhatsApp ads |
| **India (`+91`) rate card** *(+ 18% GST)* | Twilio platform fee + Meta India category fee | Service: free ≤ 1,000/mo then **₹0.1150/msg** · Utility: **₹0.1150/msg** · Auth: **₹0.1150/msg** · Marketing: **₹0.8631/msg** (INR billing profile required) |
| **Business verification & templates** | Dev testing via Sandbox `join <word>` keyword; production requires approved sender & templates | Legal entity verification via Meta Business Manager required for scale; free-form replies **only inside 24 h** after last user message |
| **Webhook signature** | `X-Twilio-Signature` — 6-step HMAC-SHA1 over full URL (incl. `?query`) + Unix case-sensitive sorted POST params (no delimiters), Base64-encoded | `X-Hub-Signature-256: sha256=<hex>` — HMAC-SHA256 over **exact raw body bytes** using Meta App Secret |
| **Interactive limits** | `twilio/quick-reply`: **3 buttons max** in-session (10 in approved templates); `twilio/list-picker`: **10 rows max, in-session 24 h only** (cannot be template-approved); numbered-text fallback in Sandbox | Free-form **Reply Buttons: 3 max**; **List Messages: 10 rows max** |
| **Media rules** | **`Body` is ignored on audio/video/doc/vCard/location** — send audio as a separate `MediaUrl`-only request. `Body` max **1,600 chars**. Error **`63005`** on unsupported/oversized media or session mismatch. | `media_id` (7 d TTL) → `GET /{ver}/{media_id}` → temp URL (5 min TTL) → `GET {url}` (Bearer) |
| **Voice note playback** | Mono `.ogg` with **Opus** codec (`≤ 512 KB`) for inline waveform bubble | `.ogg` with **Opus** codec (`audio/ogg; codecs=opus`) |
| **Inbound location** | POST params `Latitude`, `Longitude`, `Address`, `Label` *(Current Location only; Live Location unsupported)* | `messages[].location.{latitude,longitude,name,address}` |
| **Provider-side privacy** | `CreateMessage` supports `ContentRetention="discard"` and `AddressRetention="obfuscate"` (enabled by default in Advisior) | Server-side salt-hash & TTL only |

---

## 2. Voice Replies (Zero `ffmpeg` Required)

- Local host check confirmed `ffmpeg`, `cloudflared`, and `Pillow` are **not installed**.
- **Sarvam TTS (`bulbul:v3`)** supports native **`output_audio_codec="opus"`** (Ogg-wrapped Opus playable directly as a WhatsApp voice note) **only when `speech_sample_rate` is explicitly `8000`, `16000`, `24000`, or `48000` Hz** (default `22050` Hz causes HTTP `400`).
- Advisior uses `(output_audio_codec="opus", speech_sample_rate=24000)` when `WHATSAPP_SEND_VOICE_REPLIES=true`.
- **Twilio audio-upload note:** Twilio `CreateMessage` requires a publicly reachable `MediaUrl` (no direct binary upload endpoint). Until a signed public temporary media URL host is configured, `TwilioWhatsAppAdapter.send_audio()` safely returns `False` and the farmer receives the text reply. Meta supports direct binary upload via `POST /{phone_number_id}/media`.

### Visual PNG Cards Sent Inside WhatsApp (`Pillow==12.3.0`)
- **`backend/app/services/whatsapp_cards.py`** renders folk-print PNG cards delivered **directly inside the WhatsApp chat** whenever `WHATSAPP_SEND_IMAGES=true` (enabled by default):
  - Branded **Advisior Crop Advisor** welcome/menu card
  - 5-language picker card (`English`, `Kannada`, `Hindi`, `Telugu`, `Tamil`)
  - Illustrated visual option sheets for Q1 **Soil (1–6)**, Q2 **Season (1–3)**, Q3 **Rainfall (1–3)**, Q4 **Water source (1–5)**
  - Dynamic **Top-3 Crop Result Card** (5-segment Furrow Fit strip, Water/Duration/Risk tiles, top 3 matches, KCC `1800-180-1551`)
- **Delivery:** Meta uploads PNGs directly via `POST /{phone_number_id}/media`. Twilio fetches short-lived opaque-token URLs (`GET /v1/whatsapp/media/{token}.png`, 10-min TTL, zero PII) paired with the farmer's localized caption (`en`/`kn`/`hi`/`te`/`ta` shaped natively by WhatsApp — since Windows `Pillow` lacks `libraqm` Indic shaping).
- **Provisioned Twilio Content API Templates** *(via `scripts/setup_twilio_whatsapp.py --create-templates`)*:
  - `advisior_welcome_optin`: `HX7cb068e21dd0df813e75fb8295774c5a`
  - `advisior_main_menu`: `HX902d37f9b402389eb913400b873cc650`
- **Dedicated "Crop Advisor" WhatsApp display name/logo on Twilio:** Requires upgrading the Twilio Trial account + completing Meta Business Manager **Self Sign-up** in **Twilio Console → Messaging → Senders → WhatsApp Senders** (verified live: current account has only Sandbox sender `whatsapp:+14155238886`).

---

## 3. Privacy & Consent Guarantees

1. **Opt-in first:** First contact receives a privacy notice with `Start` / `Stop` buttons before any flow runs.
2. **`STOP` respected globally:** `STOP` (and localized equivalents in `kn`, `hi`, `te`, `ta`) sets `opted_out=1`, wipes `answers_json`, and silences all future messages until the user sends `START`.
3. **Salted hash only:** Phone numbers are hashed with `HMAC-SHA256(WHATSAPP_PHONE_HASH_SALT, normalized_e164)` before storage or rate limiting. **Raw phone numbers are never stored or logged.**
4. **No audio or transcript retention:** Voice bytes are processed in memory and discarded immediately after transcription; only normalized enum drafts (`soil`, `season`, `rain`, `water`) are stored temporarily for farmer confirmation.
5. **Expiring sessions:** `whatsapp_sessions` rows expire after `WHATSAPP_SESSION_TTL_MINUTES` (default `60` min; opted-out tombstones stay empty with zero PII so opt-outs persist). `whatsapp_seen_messages` keys expire after `WHATSAPP_SEEN_TTL_HOURS` (`48` h).
6. **Twilio retention controls:** Outbound Twilio messages default to `ContentRetention=discard` and `AddressRetention=obfuscate`.
7. **No data sale.**

---

## 4. Environment Variables (What You Must Provide)

Add to `backend/.env` (never commit secrets):

### Common
```dotenv
WHATSAPP_ENABLED=false
WHATSAPP_PROVIDER=twilio
WHATSAPP_PHONE_HASH_SALT=<random-32-byte-hex>
WHATSAPP_SEND_VOICE_REPLIES=false
WHATSAPP_PUBLIC_APP_URL=
```

### Twilio Sandbox / Production
```dotenv
WHATSAPP_TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
WHATSAPP_TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
WHATSAPP_TWILIO_FROM=whatsapp:+14155238886
WHATSAPP_TWILIO_WEBHOOK_URL=https://<your-tunnel>/v1/whatsapp/webhook
WHATSAPP_TWILIO_CONTENT_RETENTION=discard
WHATSAPP_TWILIO_ADDRESS_RETENTION=obfuscate
WHATSAPP_TWILIO_QUICK_REPLY_SID=
```

### Meta Cloud API *(alternative)*
```dotenv
WHATSAPP_PROVIDER=meta
WHATSAPP_META_GRAPH_VERSION=v21.0
WHATSAPP_META_APP_SECRET=
WHATSAPP_META_ACCESS_TOKEN=
WHATSAPP_META_PHONE_NUMBER_ID=
WHATSAPP_META_VERIFY_TOKEN=
```

---

## 5. Local Tunnel Test Steps (`BLOCKED` until credentials + `cloudflared`)

1. Install `cloudflared` (not currently present on this host).
2. Populate `backend/.env` with your Twilio Sandbox (or Meta test) credentials and set `WHATSAPP_ENABLED=true`.
3. Start the backend on `localhost:8000` and open a temporary tunnel:
   ```powershell
   cloudflared tunnel --url http://localhost:8000
   ```
4. Set `WHATSAPP_TWILIO_WEBHOOK_URL` to `https://<generated-host>/v1/whatsapp/webhook` (must match the exact URL configured in the Twilio Sandbox / Meta Console for signature verification).
5. Restart the backend and send a test message from your opted-in phone (`join <sandbox-word>`).
6. Remember to set `WHATSAPP_ENABLED=false` and stop `cloudflared` when finished.

---

## 6. Twilio Docs MCP Setup (Optional IDE Integration)

`https://mcp.twilio.com/docs` is registered as `twilio-docs` in `~/.gemini/config/mcp_config.json` (Streamable HTTP, no auth). It is strictly read-only for documentation/OpenAPI lookup and never calls your Twilio account at runtime.
