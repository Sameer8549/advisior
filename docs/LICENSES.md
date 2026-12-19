# Data Licences, Attribution & Terms (`docs/LICENSES.md`)

Advisior never mixes simulated values into production outputs and surfaces licence and provenance metadata on every `/v1/insights` response.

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
