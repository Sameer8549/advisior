# Frontend Simulation & Fake-Data Audit

This audit records every item identified across `frontend/` during Stage A inspection and its concrete resolution under the permanent rules in `AGENTS.md` (*Real, Never Simulated*).

| File & Line | Finding | Classification | Resolution |
| --- | --- | --- | --- |
| `frontend/src/App.tsx:145` | `window.setTimeout(() => setScreen("language"), 1250)` | Fake delay | Purged. Replaced with real startup `GET /health` reachability check (`VITE_API_URL`), navigating immediately once checked or showing a dedicated **"Cannot reach the server"** screen with Retry & Offline Mode. |
| `frontend/src/App.tsx:207` | `window.setTimeout(..., 450)` around `.screen-flood` color transition | Visual animation timer | Kept strictly minimal / switched to immediate locale switch with CSS animation completion (`onAnimationEnd`), never blocking data loading. |
| `frontend/src/App.tsx:159` | `window.setTimeout(() => setToast(null), 1800)` | Ephemeral UI toast dismissal | Allowed UI feedback timer (not data/delay simulation). |
| `frontend/src/engine/advisor.ts:187` | `Math.random().toString(36)` fallback in `getAnonymousId()` | Weak PRNG (`Math.random`) | Replaced with Web Crypto `crypto.getRandomValues` (zero `Math.random` calls remain in `frontend/src/`). |
| `frontend/src/api/client.ts:36` | Read only `VITE_API_BASE` instead of `VITE_API_URL` | Config mismatch | Updated to check `VITE_API_URL` first (with `VITE_API_BASE` backward fallback) and added startup `/health` check helper (`probeBackendHealth`). |
| `frontend/src/screens/ResultsScreen.tsx` | Offline/network failure left user on generic error screen instead of real deterministic offline rules | Missing offline rule computation | Implemented deterministic `recommendCropsOffline()` in `frontend/src/engine/offlineRecommend.ts` backed by synced `frontend/src/data/crops.json` + `reasons.json`, only activated in offline mode and labelled `"Offline result"` with rules version/age. |
| `frontend/src/App.tsx:71` & `frontend/src/engine/advisor.ts:170` | Preselected `Bengaluru (12.9716, 77.5946)` district HQ coordinates | District reference default | Kept as explicit Karnataka District HQ reference table (`KarnatakaHQDirectory`, labeled with `districtReferenceNote` in manual location sheet); real GPS overrides via `navigator.geolocation`. |
| `frontend/src/components/FieldSheets.tsx:500,709` & `frontend/src/App.tsx:180,195,254` | Hard-coded crop ID list (`["ragi", "rice", ...]`) and `"ragi"` default in planner/fields | Hard-coded list | Replaced hardcoded list in `MandiSheet` and `PlannerSheet` with dynamic load from `GET /v1/crops` (falling back offline to synced `frontend/src/data/crops.json`). |
| `frontend/src/screens/SoilCardScreens.tsx:88` & `frontend/src/index.css:1679` | `.sample-card` CSS class inside camera reticle UI | Naming ("sample") | Renamed class to `.card-frame-preview` to remove `"sample"` identifier ambiguity. |
| `frontend/src/screens/QuestionFlowScreen.tsx:270`, `AskAdvisorScreen.tsx:70`, `FieldsScreens.tsx:168` | `setTimeout` enforcing `MAX_AUDIO_SECONDS` (15 s / 6 s cap) | Safety duration cap | Allowed privacy/payload cap per `AGENTS.md` (auto-stops MediaRecorder at max duration). |
| `frontend/src/utils/audio.ts:28` | PCM `samples` variable naming | Audio PCM buffer math | Verified: linear PCM Float32Array encoding, not mock data. |
| `frontend/src/api/types.ts:217` | `years_sampled` in OpenAPI type | Generated schema field | Verified: mirrors `OutlookResponse.years_sampled` from backend `/openapi.json`. |
