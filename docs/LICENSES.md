# Data Licences, Attribution & Terms (`docs/LICENSES.md`)

Advisior never mixes simulated values into production outputs and surfaces licence and provenance metadata on every `/v1/insights` response.

## Project code license: MIT

The original source code in this repository is licensed under the **MIT License** — see [`/LICENSE`](../LICENSE) (`Copyright (c) 2026 Abdul Sameer`).

Root `package.json` and `frontend/package.json` declare `"license": "MIT"`. (`backend/pyproject.toml` contains only `pytest` and `ruff` tool settings with no `[project]` packaging table, so no packaging table was added solely for this.)

## Not covered by the MIT license

The MIT License applies **only** to original project source code. The items below keep their own licenses and terms of service:

- **Open-Meteo** (Weather Forecast & ERA5/ERA5-Land Archive) — **CC BY 4.0**; public free API tier is **non-commercial** (see §1 below).
- **`data.gov.in` & DES/UPAg Official Statistics** (Agmarknet mandi prices & APY crop yields) — **GODL-India** (see §§2–3 below).
- **ICRISAT District Level Database (DLD)** — **CC BY 4.0** (see §4 below).
- **ISRIC SoilGrids 2.0** (`backend/app/data/soil/soilgrids_india_v1.npz`) — **CC BY 4.0**, citation Poggio et al. (2021) (see §6 below).
- **geoBoundaries India ADM2** — **ODbL 1.0** (see §7 below).
- **Copernicus Sentinel-2 L2A & OpenFreeMap / OpenStreetMap** — Copernicus free/open terms & **ODbL 1.0** (see §8 below).
- **External API Providers** (governed by each provider's current terms of service; zero API keys or outputs are relicensed under MIT):
  - **Sarvam AI** (STT, TTS, Translate, Vision OCR) — https://docs.sarvam.ai/api/llms.txt
  - **Gnani Vachana** (Indic STT/TTS backup) — https://docs.gnani.ai/
  - **Groq Cloud** (LLM streaming, guard, Whisper STT) — https://console.groq.com/docs
  - **Twilio** (WhatsApp Sandbox demo webhook & outbound messaging) — https://www.twilio.com/en-us/legal/tos
  - **Meta WhatsApp Cloud API** (optional primary adapter) — https://developers.facebook.com/terms/
- **Bundled Self-Hosted Fonts** (`@fontsource/anek-latin`, `@fontsource/anek-kannada`, `@fontsource/anek-devanagari`, `@fontsource/anek-tamil`, `@fontsource/anek-telugu`, all `v5.3.1`) — **SIL Open Font License 1.1 (`OFL-1.1`)** (Google Inc. / Ek Type). Redistributing fonts under OFL-1.1 is compatible with MIT code; do not sell standalone font files.
- **Third-Party Software Dependencies** — see [`docs/THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).
- **ML Model Training Datasets** (raw datasets are **not** committed to git):
  - `backend/app/data/model.joblib` (legacy auxiliary scorer): trained on Kaggle **Crop Recommendation Dataset** (`https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset`, **Apache 2.0**). Never used when farmer `soil_test` is provided due to unit mismatch.
  - `backend/app/data/season_risk_model.joblib` (display-only, `applied_to_ranking=false`): trained on `ml/data/season_risk_dataset.csv.gz`, derived from `data.gov.in` APY (**GODL-India**), `geoBoundaries IND ADM2` (**ODbL 1.0**), Open-Meteo ERA5 (**CC BY 4.0**, free tier non-commercial), and ISRIC SoilGrids 2.0 (**CC BY 4.0**).
- **Agronomic advice disclaimer:** Crop recommendations are decision support; agronomy values marked `TODO-VERIFY` are still under expert review and this is not professional advice.

## Third-Party Data Sources & Attributions

## 1. Open-Meteo (Weather Forecast & Historical Weather Archive)
- **URL**: https://open-meteo.com/en/docs and https://open-meteo.com/en/docs/historical-weather-api
- **Underlying Climate Data**: ECMWF / Copernicus Climate Change Service **ERA5** (~25 km grid) and **ERA5-Land** (~9 km / ~0.1° grid).
- **Licence**: **Creative Commons Attribution 4.0 International (CC BY 4.0)** — data may be shared and adapted with visible attribution (**`Weather data by Open-Meteo.com`**, CC BY 4.0).
- **Exclusive District Climate Source**: Open-Meteo ERA5 / ERA5-Land is the **sole** weather source used in Advisior's district climate history, statistics, and `/ml` season-risk training. External datasets such as NASA POWER may be used strictly for offline read-only diagnostic comparison (see `docs/DATA_SOURCES.md`) and are never merged into production datasets or model features.
- **Free-Tier Commercial Restriction & Weighted Rate Limits**:
  - Open-Meteo's public API (`api.open-meteo.com`, `archive-api.open-meteo.com`) is strictly **non-commercial free tier**, enforcing weighted limits of **`600` calls/minute**, **`5,000` calls/hour**, and **`10,000` calls/day** (`weight = locations * max(1, (variables * models) / 10) * max(1, days / 14)`).
  - Any commercial deployment requires purchasing a commercial Open-Meteo API plan (`customer-api.open-meteo.com`) or self-hosting Open-Meteo's AGPLv3 backend.
  - To respect rate limits and preserve sub-1.5 s latency, `/v1/insights` caches 30-year historical archives long-term by coordinates rounded to `0.1°` and caches live 7-day forecasts for `15` minutes. Offline dataset ingestion (`ml/build_season_risk_dataset.py`) tracks weighted usage per window, requests only overlapping yield years with one location per call, honours `Retry-After`, and checkpoints per district.

## 2. data.gov.in (Open Government Data Platform India)
- **Datasets Used**:
  - Live Daily Mandi Prices (`Agmarknet`): https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070
  - Historical District-wise, Season-wise Crop Production Statistics (1997 onwards): https://api.data.gov.in/resource/35be999b-0208-4354-b557-f6ca9a5355de
- **Source Ministry**: Directorate of Economics and Statistics (DES), Department of Agriculture & Farmers Welfare (DA&FW), Ministry of Agriculture & Farmers Welfare, Government of India.
- **Licence**: **Government Open Data License - India (GODL-India)** (https://data.gov.in/government-open-data-license-india).
  - Permits worldwide, royalty-free commercial and non-commercial reuse and derivative works subject to source attribution and non-misrepresentation.

## 3. Directorate of Economics & Statistics (DES) APY & UPAg Portal
- **URLs**: https://desagri.gov.in/ / https://aps.dac.gov.in/ / https://upag.gov.in/
- **Terms**: Public Indian government open agricultural statistics aligned with **GODL-India**; source acknowledgment required (`Directorate of Economics and Statistics, Department of Agriculture & Farmers Welfare, GoI`).
- **Unit Note**: Official Indian APY tables report `Cotton(lint)` production in **bales of 170 kg** (`1 bale = 0.17 tonnes`), whereas foodgrains, pulses, oilseeds, and sugarcane report production in metric **tonnes**.

## 4. ICRISAT District Level Database (DLD)
- **URL**: https://data.icrisat.org/dld/
- **Licence**: **Creative Commons Attribution 4.0 International (CC BY 4.0)** (published open-access with Tata-Cornell Institute, offered as-is with attribution required).
- **Methodology Note**: Covers 19 major Indian states from 1966 onwards normalized to a **1966 base district boundary** (split districts apportioned back to parent districts). Suitable as an offline CSV fallback source via `scripts/ingest_yield.py --input <csv>`.

## 5. Agronomic Reference Tables (`TODO-VERIFY`)
- **Soil Health Card Guidelines**: https://soilhealth.dac.gov.in/ (`TODO-VERIFY` until agronomist sign-off).
- **Typical Soil Horizons**: ICAR–NBSS&LUP benchmark soil orders (https://nbsslup.icar.gov.in/, explicitly labelled `typical`, `TODO-VERIFY`).
- **Crop Water, Dry-Spell & Root-Depth Thresholds**: ICAR / FAO-56 conservative baseline parameters (`TODO-VERIFY`).
- **MSP & Sugarcane FRP History**: PIB / CACP / DFPD Government notifications (`https://pib.gov.in/`, `https://dfpd.gov.in/`, `TODO-VERIFY`).
- **SoilGrids Texture & Soil Tile Mapping Rules**: `backend/app/data/soil_type_mapping.json` (`TODO-VERIFY`, source `https://nbsslup.icar.gov.in/`).

## 6. ISRIC SoilGrids 2.0 (Global Gridded Soil Information)
- **Documentation & Data Hosting**: https://docs.isric.org/globaldata/soilgrids/ and https://files.isric.org/soilgrids/latest/
- **Licence**: **Creative Commons Attribution 4.0 International (CC BY 4.0)** (`https://creativecommons.org/licenses/by/4.0/`).
- **Required Citation**:
  > Poggio, L., de Sousa, L. M., Batjes, N. H., Heuvelink, G. B. M., Kempen, B., Ribeiro, E., and Rossiter, D. (2021). SoilGrids 2.0: producing soil information for the globe with quantified spatial uncertainty. *SOIL*, 7, 217–240. https://doi.org/10.5194/soil-7-217-2021
- **Runtime Policy**: The SoilGrids REST API (`https://rest.isric.org/`) is beta without an uptime guarantee and enforces a fair-use cap of 5 requests/minute; the application therefore **never** calls `rest.isric.org` at runtime and instead reads a pre-sampled regional subset over India (`backend/app/data/soil/soilgrids_india_v1.npz`) derived from ISRIC's official Cloud Optimized GeoTIFFs / WCS layers.
- **Display & Ranking Separation**: Every UI surface presenting SoilGrids values carries `"Estimated from a global map, not a lab test"`; estimates are never used as crop ranking inputs beyond the farmer-confirmed Q1 soil tile suggestion.

## 7. geoBoundaries India ADM2 District Boundaries (`IND-ADM2-76128533`)
- **URL**: https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/
- **Source**: Pathways Data Pvt. Ltd., `lgdirectory.gov.in` (boundary year represented: `2021`).
- **Licence**: **Open Data Commons Open Database License 1.0 (ODbL 1.0)**.
- **Use**: Polygon centroids computed offline in pure Python (`ml/build_season_risk_dataset.py`) to align district-level official APY yield statistics with Open-Meteo archive weather and SoilGrids features.

## 8. Copernicus Sentinel-2 L2A & OpenFreeMap (Satellite NDVI Plot — Flag-Gated)
- **Satellite Data**: **Copernicus Sentinel-2 L2A** via **Copernicus Data Space Ecosystem (CDSE) Sentinel Hub Statistical API** (`https://dataspace.copernicus.eu/`).
  - **Licence**: Free, full, and open access under the Copernicus programme terms (attribution required: **`Contains modified Copernicus Sentinel data`**).
  - **Free Quota**: `10,000` Processing Units/month and `10,000` requests/month per account (`300 req/min`, `300 PU/min`). Plot area is capped at `25 ha` and responses are cached by rounded polygon hash.
  - **Display Rule**: Always labelled `"Satellite estimate, 10 m, cloud gaps shown"`; cloud gaps (`SCL` classes `3, 8, 9, 10, 11` or `valid_pixel_ratio < 0.5`) remain `null` and are never interpolated.
- **Basemap Vector Tiles**: **OpenFreeMap** (`https://openfreemap.org/`, style `https://tiles.openfreemap.org/styles/liberty`) powered by OpenStreetMap data.
  - **Licence**: **Open Data Commons Open Database License 1.0 (ODbL 1.0)** — visible attribution **`© OpenStreetMap contributors`** required on every map view.
  - **Policy**: Never calls `tile.openstreetmap.org` directly. Polygons drawn by farmers are stored strictly on-device (`localStorage`) and never stored in the backend database.

## 9. Bundled Data & Asset Provenance Audit

Every tracked asset under `backend/app/data/`, `docs/media/`, and `frontend/` (audited `2026-12-22`; raw ML datasets are **not** committed):

| Path / Asset Group | Origin & Terms | Status |
| :--- | :--- | :--- |
| `backend/app/data/crops.json`, `day_advice.json`, `reasons.json`, `feature_flags.json`, `languages.json`, `synonyms/*.json`, `whatsapp_messages.json`, `kb_index.json`, `yield/district_aliases.json` | Original project files (MIT with repo code); agronomic thresholds carry `TODO-VERIFY` | Known |
| `backend/app/data/yield/{cotton,groundnut,jowar,maize,ragi,rice,sugarcane,tur}.json`, `yield/manifest.json` | `data.gov.in` resource `35be999b-0208-4354-b557-f6ca9a5355de` (`GODL-India`) | Known |
| `backend/app/data/soil/soilgrids_india_v1.{npz,meta.json}` | ISRIC SoilGrids 2.0 (`CC BY 4.0`, Poggio et al. 2021) | Known |
| `backend/app/data/msp.json`, `msp_history.json`, `wpi_india.json`, `schemes.json`, `cost_of_cultivation.json` *(empty)*, `soil_test_thresholds.json`, `soil_profiles.json`, `soil_type_mapping.json` | Official GoI / ICAR / RBI / PIB / NRCS references (`TODO-VERIFY`, public government disclosures) | Known (`TODO-VERIFY`) |
| `backend/app/data/model.joblib`, `model_meta.json` | Trained on Kaggle **Crop Recommendation Dataset** (`https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset`, **Apache 2.0**; raw CSV not committed) | Known |
| `backend/app/data/season_risk_model.joblib`, `season_risk_meta.json` | Trained on `data.gov.in` APY (`GODL-India`) + `geoBoundaries IND ADM2` (`ODbL 1.0`) + **Open-Meteo ERA5 (`CC BY 4.0`, free tier non-commercial)** + SoilGrids 2.0 (`CC BY 4.0`) | **needs owner decision** *(commercial use of Open-Meteo free-tier derived weights)* |
| `backend/app/data/karnataka_markets.json` | Listed as `"Approximate Karnataka district HQ coordinates"` (`TODO-VERIFY`); no upstream dataset URL/license cited | **needs owner decision** |
| `docs/media/readme/*.svg` (9 animated SVGs), `docs/media/readme/app-walkthrough.gif` | Original project artwork generated from repo screenshots (MIT with repo code) | Known |
| `docs/media/manifest.json` | References local/gitignored `advisior_demo_kn.webm` and `docs/media/screenshots/*.png` (not committed) | **needs owner decision** *(confirm local-only)* |
| `frontend/src/components/plants/*` | 8 original folk-print botanical SVG crop illustrations & icons authored in Phase 12 (MIT) | Known |
| `frontend/public/favicon.png` (`2,410` bytes) | Imported in initial Figma Make commit `7bacba2`; original generator/license not recorded | **needs owner decision** *(recommend replacing with original leaf-mark SVG/PNG)* |
