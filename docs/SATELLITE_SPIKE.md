# Satellite NDVI Feasibility Spike (`docs/SATELLITE_SPIKE.md`)

Date: `2026-12-19`
Scope: Evaluate Sentinel-2 L2A polygon NDVI statistics for small Indian farm plots (`0.01–25 ha`) over the last 2–3 cropping seasons without adding heavy raster libraries (`GDAL`, `rasterio`, `odc-stac`) to the hosted Python backend.

## 1. Decision Table

All unauthenticated endpoints were probed live against a Bengaluru test polygon (`77.594–77.595°E, 12.971–12.972°N`, Kharif 2026):

| Criterion | Copernicus Data Space (CDSE — Sentinel Hub Statistical API) | Microsoft Planetary Computer (MPC — STAC + Data API `/item/statistics`) |
| --- | --- | --- |
| **Free quota & rate limits** | **10,000 Processing Units (PU)/month** + **10,000 requests/month** per account (resets 1st of month). Rate limits: `300 req/min`, `300 PU/min`. Minimum `0.01 PU` per successful `2XX` Statistical API call. | No published fixed numeric cap on public STAC/Data API; shared community pool (throttling / HTTP 429 on bursts). |
| **Licence & attribution** | Copernicus Sentinel full, free & open data (attribution required). | `sentinel-2-l2a` is Copernicus Sentinel open data (attribution required); MPC platform terms apply. |
| **Authentication** | Free CDSE account + OAuth2 client credentials (`CDSE_CLIENT_ID`, `CDSE_CLIENT_SECRET`). | None required for STAC search or `/api/data/v1/item/statistics` (public SAS signing endpoint). |
| **Server-side processing (no `rasterio`/GDAL)** | **Yes — single HTTP POST** returns a full multi-season NDVI time-series JSON (`mean`, `min`, `max`, `stdev`, percentiles, valid-pixel count per date). | **Partial — works without `rasterio`**, via `POST /api/data/v1/item/statistics` (`expression=(B08-B04)/(B08+B04)`), **but 1 HTTP call per scene** (30–60 calls per 2–3 seasons). |
| **Cloud masking quality (`SCL`)** | **High (pixel-level):** Evalscript excludes `SCL` classes `3` (cloud shadow), `8` (cloud medium prob.), `9` (cloud high prob.), `10` (thin cirrus), and `11` (snow/ice) **before** aggregating polygon NDVI. | **Lower without client raster stack:** Filtering relies on scene-wide `eo:cloud_cover` metadata (`<40%`) rather than single-pass per-pixel `SCL` evalscript masking inside `/item/statistics`. |
| **Live probe result** | STAC/OData: `HTTP 200` (`3,562 ms`, `3,911 bytes`); Auth endpoint: `HTTP 200` (`2,302 ms`, `7,201 bytes`). Live Stats API execution awaits OAuth credentials (`BLOCKED`). | STAC root: `HTTP 200` (`1,179 ms`); SAS: `HTTP 200` (`1,678 ms`); Kharif 2026 search (`<40%` cloud): `HTTP 200` (`2,763 ms`, 3 items, sample `S2B_MSIL2A_20261029T050929_R019_T43PGQ_20261029T105708`, cloud `0.0188%`); `/item/statistics` NDVI polygon: `HTTP 200` (`4,868 ms`, `min: 0.0335`, `max: 0.4962`). |
| **Fits small hosted Python service?** | **Yes** — single JSON POST + SQLite cache. | **Marginal** — 30–60 × ~4.9 s sequential calls per uncached plot risks timeouts & 429s. |

## 2. MapLibre Vector Tile Source Verification

- **Disallowed:** `tile.openstreetmap.org` (OSMF tile usage policy prohibits heavy application usage).
- **Selected:** **OpenFreeMap** (`https://tiles.openfreemap.org/styles/liberty`).
  - Live probe: `HTTP 200` (`1,495 ms`, `43,311 bytes`).
  - Free open-source vector tiles derived from OpenStreetMap, no API key, no cookies or IP tracking.
  - Visible attribution required: `© OpenStreetMap contributors`.

## 3. Recommendation & Architecture

- **Primary provider:** **Copernicus Data Space Ecosystem (CDSE — Sentinel Hub Statistical API)** behind `satellite_ndvi_plot` (`false` by default) and `SATELLITE_NDVI_ENABLED=false`.
- **Rationale:**
  1. Single HTTP POST handles 2–3 seasons of 10 m Sentinel-2 L2A NDVI with zero heavy raster libraries on our backend.
  2. Pixel-level `SCL` masking (`{3, 8, 9, 10, 11}`) produces trustworthy cloud flags during India's cloudy Kharif monsoon.
  3. Observations where `valid_pixel_ratio < 0.5` or `sampleCount == 0` return `ndvi_mean: null` and `cloud_gap: true` — **never interpolated or gap-filled**.
  4. Polygon area is capped (`0.01–25.0 ha`) to protect the monthly `10,000 PU` free quota, and results are cached in SQLite (`insights_archive_cache`) keyed by SHA-256 of coordinates rounded to 5 decimals plus the season date range.
  5. Drawn plot polygons are persisted **on the device only** (`localStorage`), never stored in the backend database.
- **Label:** Every UI surface presenting satellite NDVI carries `"Satellite estimate, 10 m, cloud gaps shown"` in all five languages (`en`, `kn`, `hi`, `te`, `ta`).

## 4. Known Blocker / Next Step for Live Verification

- Live calls against CDSE Statistical API (`https://sh.dataspace.copernicus.eu/api/v1/statistics`) require free OAuth client credentials (`CDSE_CLIENT_ID`, `CDSE_CLIENT_SECRET`) created in the CDSE dashboard. Until supplied, live CDSE tests are explicitly marked **`BLOCKED`**, while validation, cloud-gap preservation, caching, flag-gating, and UI tests pass deterministically offline.
