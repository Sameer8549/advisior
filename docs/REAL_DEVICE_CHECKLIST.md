# Real Device Verification Checklist (Android & iPhone)

Run this checklist on a **physical Android phone** (Chrome) and **physical iPhone** (Safari) over **HTTPS** (required for `getUserMedia` mic/camera, `geolocation`, Service Worker, and PWA install on real devices).

## 1. Local HTTPS Tunnel Setup (Windows)

1. Start both servers in one PowerShell terminal:
   ```powershell
   cd C:\dev\advisior
   pnpm dev:all
   ```
   This starts FastAPI on `http://127.0.0.1:8000` and Vite on `http://127.0.0.1:8443` (or run `pnpm --dir frontend preview --host 127.0.0.1 --port 4173`).
2. Expose the frontend and backend over HTTPS (use **Cloudflare Quick Tunnel** or **ngrok**):
   - **Option A — Cloudflare Tunnel (`cloudflared`)**:
     ```powershell
     # Terminal 1: expose backend
     cloudflared tunnel --url http://127.0.0.1:8000
     # Copy the https://<backend>.trycloudflare.com URL and export before starting Vite:
     # $env:VITE_API_URL = "https://<backend>.trycloudflare.com"
     # Terminal 2: expose frontend
     cloudflared tunnel --url http://127.0.0.1:8443
     ```
   - **Option B — ngrok**:
     ```powershell
     ngrok http 8000
     # Set $env:VITE_API_URL to the ngrok HTTPS backend URL, restart Vite, then:
     ngrok http 8443
     ```
3. Temporarily set `FRONTEND_ORIGIN` in `backend/.env` to match the HTTPS frontend tunnel origin (never commit secrets or tunnel URLs), restart backend, and open the HTTPS frontend URL on each phone.

## 2. Device Pass / Fail Matrix

Mark each cell `PASS` or `FAIL` with device model & OS version:
- **Android device tested**: `______________________` (OS: `________`, Browser: `Chrome ________`)
- **iPhone tested**: `______________________` (iOS: `________`, Browser: `Safari ________`)

| Check | What to Test on Device | Android Result | iPhone Result | Notes |
| --- | --- | --- | --- | --- |
| **1. Microphone & Voice** | Tap Voice FAB / Mic on Question Flow (`en` or `kn`); speak field conditions (`< 15s`); verify confirmation chips appear and tap Confirm (`webm`/`mp4` -> `16 kHz` WAV fallback if rejected). Test Deny Mic permission -> shows denied banner & tap-tiles remain usable. | | | |
| **2. Camera & Soil Card** | Tap Scan Soil Card -> Take Photo -> capture a Soil Health Card photo -> verify `pH/N/P/K` extraction + `"from your card"` advice. Test Camera Denied -> Manual Entry validates `pH 3–10` cleanly. | | | |
| **3. GPS & Manual Location** | Allow Location permission -> lat/lon updates cleanly; Deny Location -> Manual Location bottom sheet opens, district selector works, shows provenance note. | | | |
| **4. PWA Install** | Android Chrome: Menu -> **Install app**. iPhone Safari: Share icon -> **Add to Home Screen**. Launch from home screen icon (`standalone` display mode, splash/app shell). | | | |
| **5. Offline Mode** | Turn on Airplane Mode -> reload installed PWA -> app shell loads from Service Worker, cached weather shows **Cached offline · Last updated X ago**, Crop Advisor produces deterministic **Offline result** from `crops.json`. | | | |
| **6. Orientation Rotate** | Rotate Portrait <-> Landscape across Home, Question Flow, Results Poster, Ask Advisor, and Open Sheets (`568x320`/`844x390` proportions): zero clipped buttons, zero horizontal page overflow. | | | |
| **7. 200% OS Font Scaling** | Set OS Accessibility Display/Text Size to `200%` AND toggle App Settings Text Size (`A / A / A`) across `en`, `kn`, `te`, `hi`, `ta`: Indic glyphs unclipped, buttons stay `>= 48px`, no overlapping cards. | | | |
| **8. TalkBack / VoiceOver** | Enable Android TalkBack or iOS VoiceOver: focus lands cleanly on new screen `<h1>`, bottom sheet traps Tab/swipe focus, all icon buttons announce accessible labels, results announce via `aria-live`. | | | |
| **9. Data Saver Mode** | Enable OS Data Saver (`Save-Data` header/hint) or App Settings Data Saver switch: morph/pulse animations stop immediately, core advice remains functional. | | | |
| **10. Virtual Keyboard Overlap** | Focus `Ask Crop Advisor` textarea, `Soil Card` N/P/K/pH inputs, and `Season Check-In` note input while OS keyboard is open: focused field and primary Submit/Save button remain visible (`visualViewport` clearance). | | | |
| **11. System Back Gesture** | Navigate `Home -> Q1 -> Q2 -> Q3 -> Review -> Results`: swipe back (iOS) or tap Android system Back repeatedly -> steps backward cleanly one step/screen at a time without exiting the app prematurely. | | | |
