# Frontend Deployment Guide (`docs/DEPLOY_FRONTEND.md`)

> [!IMPORTANT]
> **Status:** Pre-deployment documentation (`main`). **No cloud hosting has been modified.**

## 1. Build Output & Environment Variables

- **Build command:** `pnpm install --frozen-lockfile && pnpm build` inside `frontend/`.
- **Output directory:** `frontend/dist/` (static SPA bundle; lazy chunk for MapLibre `FieldPlotMap`).
  *(3D soil cross-section: removed by owner decision on 2026-12-20; replaced by data panels.)*
- **Required build-time env var:**
  - `VITE_API_URL=https://<your-backend-origin>` — backend API base URL (no trailing slash).
- **Optional build-time env var:**
  - `VITE_WHATSAPP_BOT_NUMBER=<digits>` — only if linking the sticky-note WhatsApp button to a production sender.

## 2. Hosting Requirements

1. **HTTPS origin:** Required for Service Worker (`sw.js`), Geolocation, Web Audio microphone recording, and camera/Soil Health Card upload.
2. **SPA fallback:** Route unknown paths (e.g. `/internal/review`, `/dev/plants` disabled in prod) to `/index.html` with `200 OK`.
3. **CORS alignment:** Set `FRONTEND_ORIGIN` on the backend AppSail service to the exact frontend HTTPS origin(s), comma-separated (no wildcard `*`).
4. **No SSE buffering:** Ask-the-Advisor (`POST /v1/ask`) uses `fetch` + `ReadableStream` SSE with `Cache-Control: no-store` and `X-Accel-Buffering: no`; do not cache or buffer `/v1/ask` in CDN/proxy rules.
5. **Service Worker updates:** Bump `CACHE_NAME` in `frontend/public/sw.js` on releases affecting HTML/CSS/assets (currently `crop-advisor-v4`, network-first for HTML navigation).

## 3. Language & Bundle Rules

- Strict 5-language scope: `en`, `kn`, `hi`, `te`, `ta` only (`scripts/check_language_scope.py`).
- Light-mode folk-print lock: `color-scheme: only light` in `index.html` and `src/index.css`.
- Lighthouse mobile budget: `>= 90` (`frontend/lighthouserc.json`).
