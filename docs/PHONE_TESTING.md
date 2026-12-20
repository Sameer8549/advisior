# Phone Testing & Security Guide (`docs/PHONE_TESTING.md`)

> [!WARNING]
> Phone previews proxy `/v1/*` to your local backend, which holds real provider API keys. Keep the preview **stopped** unless actively testing, and press `Ctrl+C` as soon as you finish.

## 1. Plain LAN HTTP (UI & API checks only)

`pnpm dev:https` is **not** configured in `frontend/package.json`. For quick UI checks over Wi-Fi, use the **temporary token-gated preview** (`scripts/phone_preview.mjs`) instead of an open `vite preview --host 0.0.0.0`:

```powershell
pnpm --dir frontend build
node scripts/phone_preview.mjs
```

What it enforces:
1. Generates a random **one-time `?code=` link** printed only in your terminal.
2. Exchanges that code once (constant-time check) for an `HttpOnly; SameSite=Lax` cookie; subsequent requests without the cookie receive `401`.
3. Keeps the backend's rate limiter active (`127.0.0.1:8000`).
4. Logs every provider-facing request (`/v1/ask`, `/v1/voice/*`, `/v1/understand`, `/v1/soil-card/parse`, `/v1/insights`, `/v1/mandi/*`, `/v1/weather`, `/v1/outlook`) with a running `provider_calls` counter.
5. **Windows Firewall:** Allow Node.js on **Private networks only** (never Public).

## 2. Plain HTTP Limitations

Opening `http://<LAN-IP>:4173` on a phone browser does **not** support:
- Service Worker (`sw.js`) / offline shell
- Microphone (voice recording)
- Camera (Soil Health Card scanning)
- Geolocation

## 3. HTTPS Testing on Phone (`cloudflared` Tunnel)

When you need Service Worker, microphone, camera, or geolocation on your phone:

```powershell
# Terminal 1 (token-gated local preview)
node scripts/phone_preview.mjs

# Terminal 2 (temporary HTTPS tunnel)
cloudflared tunnel --url http://127.0.0.1:4173
```

Open the printed `https://*.trycloudflare.com/?code=<one-time-code>` URL on your phone. **Stop both terminals (`Ctrl+C`) immediately after testing.**
