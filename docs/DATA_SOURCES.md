# Data Sources, Ingestion & Coverage (`docs/DATA_SOURCES.md`)

Advisior uses exclusively verified external APIs and official open datasets ingested into compact versioned files under `backend/app/data/yield/` — zero simulated or fabricated series.

## 1. District-Wise, Season-Wise Yield Ingestion (`scripts/ingest_yield.py`)

### Automated Live Fetch (`data.gov.in` API)
- **Resource ID**: `35be999b-0208-4354-b557-f6ca9a5355de` (*District-wise, season-wise crop production statistics from 1997*, Directorate of Economics & Statistics, Ministry of Agriculture & Farmers Welfare, GoI).
- **Endpoint**: `https://api.data.gov.in/resource/35be999b-0208-4354-b557-f6ca9a5355de`
- **Command**:
  ```powershell
  .\backend\.venv\Scripts\python.exe scripts/ingest_yield.py
  ```
- Requires `DATA_GOV_IN_API_KEY` in `backend/.env` and filters strictly to Advisior's **8 crops** (`tur`, `jowar`, `cotton`, `rice`, `maize`, `ragi`, `groundnut`, `sugarcane`).
- **Cotton Unit Normalization**: Per DES/UPAg convention, `Cotton(lint)` production in `data.gov.in` is reported in **170 kg bales** (`1 bale = 0.17 tonnes`), whereas all other 7 crops report metric tonnes. `scripts/ingest_yield.py` converts Cotton production to tonnes and computes `yield_kg_ha = (production_bales * 170) / area_ha`.

### Manual Download Steps (When Network or API is Blocked)
Some `data.gov.in` / DES / ICRISAT resources lack live API endpoints or require browser downloads:
1. **`data.gov.in` CSV**: Visit `https://data.gov.in/catalog/district-wise-season-wise-crop-production-statistics`, download the CSV export, and run:
   ```powershell
   .\backend\.venv\Scripts\python.exe scripts/ingest_yield.py --input path\to\apy.csv
   ```
2. **DES APY / UPAg Portal**: Visit `https://desagri.gov.in/` or `https://upag.gov.in/` (Unified Portal for Agricultural Statistics), export District-level Area, Production, and Yield CSV for the 8 crops, and pass it via `--input`.
3. **ICRISAT District Level Database (DLD)**: Register free open access at `https://data.icrisat.org/dld/`, download the Area-Production-Yield CSV (1966-base apportioned districts across 19 states, CC BY 4.0), and pass it via `--input`.

### District Normalization & Honest Fallback
- District renames (e.g., `BELGAUM -> BELAGAVI`, `GULBARGA -> KALABURAGI`, `BELLARY -> BALLARI`, `BIJAPUR -> VIJAYAPURA`, `MYSORE -> MYSURU`, `SHIMOGA -> SHIVAMOGGA`, `TUMKUR -> TUMAKURU`, `CHIKMAGALUR -> CHIKKAMAGALURU`, `BANGALORE -> BENGALURU URBAN`, `MANGALURU -> DAKSHINA KANNADA`) and split parent mappings are defined explicitly in `backend/app/data/yield/district_aliases.json`.
- **Fallback Hierarchy**:
  1. Normalized district + state + season (`whole_year` fallback for perennial/annual crops such as Sugarcane or 2005+ Cotton when crop-season rows are reported annually).
  2. State aggregate (`scope: "state"`, computed as `sum(production) * 1000 / sum(area)` with explicit `fallback_reason`).
  3. `null` series (`status: "empty"`, `scope: "none"`) with an explicit reason — **never fabricated**.

---

## 2. Per-Crop Coverage (`backend/app/data/yield/`)

| Crop ID | States | Districts (All-India) | Karnataka Districts | Year Span | File Size (Bytes) |
| --- | ---: | ---: | ---: | --- | ---: |
| `cotton` | 25 | 375 | 28 | 1997–2014 | 377,472 |
| `groundnut` | 27 | 488 | 30 | 1997–2015 | 740,335 |
| `jowar` | 22 | 425 | 25 | 1997–2014 | 591,987 |
| `maize` | 31 | 617 | 30 | 1997–2015 | 1,158,510 |
| `ragi` | 20 | 314 | 22 | 1997–2015 | 358,317 |
| `rice` | 33 | 631 | 30 | 1997–2015 | 1,300,702 |
| `sugarcane` | 31 | 580 | 30 | 1997–2015 | 689,101 |
| `tur` | 29 | 564 | 28 | 1997–2014 | 626,577 |

---

## 3. Per-State Coverage (`data.gov.in` Ingested APY)

| State / UT | Crops Covered (of 8) | Districts Covered | Year Span |
| --- | ---: | ---: | --- |
| Andaman and Nicobar Islands | 5 | 3 | 2000–2010 |
| Andhra Pradesh | 8 | 13 | 1997–2014 |
| Arunachal Pradesh | 4 | 17 | 1997–2014 |
| Assam | 5 | 27 | 1997–2014 |
| Bihar | 8 | 38 | 1997–2014 |
| Chandigarh | 3 | 1 | 1998–2010 |
| Chhattisgarh | 8 | 27 | 2000–2014 |
| Dadra and Nagar Haveli | 7 | 1 | 1998–2014 |
| Goa | 4 | 2 | 1997–2014 |
| Gujarat | 8 | 26 | 1997–2012 |
| Haryana | 7 | 21 | 1997–2012 |
| Himachal Pradesh | 8 | 12 | 1998–2010 |
| Jammu and Kashmir | 7 | 21 | 1997–2014 |
| Jharkhand | 5 | 24 | 2002–2010 |
| **Karnataka** | **8** | **30** | **1997–2014** |
| Kerala | 8 | 14 | 1998–2014 |
| Madhya Pradesh | 8 | 51 | 1997–2013 |
| Maharashtra | 8 | 35 | 1997–2014 |
| Manipur | 5 | 9 | 1997–2007 |
| Meghalaya | 5 | 11 | 1997–2014 |
| Mizoram | 6 | 8 | 1997–2009 |
| Nagaland | 8 | 11 | 1997–2014 |
| Odisha | 8 | 30 | 1997–2015 |
| Puducherry | 6 | 4 | 1998–2014 |
| Punjab | 7 | 22 | 1997–2014 |
| Rajasthan | 7 | 33 | 1997–2010 |
| Sikkim | 2 | 4 | 1998–2015 |
| Tamil Nadu | 8 | 31 | 1997–2013 |
| Telangana | 8 | 10 | 1997–2014 |
| Tripura | 6 | 8 | 1998–2014 |
| Uttar Pradesh | 8 | 75 | 1997–2014 |
| Uttarakhand | 7 | 13 | 2000–2014 |
| West Bengal | 8 | 18 | 1997–2014 |

---

## 4. Other Data Blocks in `/v1/insights`
- **Rainfall History & Dry Spells**: Open-Meteo Historical Weather Archive (`ERA5-Land` ~9 km / `ERA5` ~25 km daily reanalysis), 30 full seasonal cycles, cached long-term at `0.1°` coordinate rounding (**Weather data by Open-Meteo.com**).
- **Soil Moisture & Temperature Depths**: Open-Meteo Forecast API (`soil_moisture_{0_to_1,1_to_3,3_to_9,9_to_27,27_to_81}cm`, `soil_temperature_{0,6,18,54}cm`), cached 15 minutes.
- **Typical Soil Horizons & Crop Thresholds**: Static benchmark tables (`TODO-VERIFY`, marked with source URLs to ICAR-NBSS&LUP, ICAR-CRIDA, FAO-56, PIB/CACP/DFPD).
- **Live Mandi Prices**: `data.gov.in` Agmarknet resource `9ef84268-d588-465a-a308-a864a43d0070` (latest daily arrival snapshot only; never forecasted).

---

## 5. Open-Meteo ERA5 vs NASA POWER AG Diagnostic Comparison (Read-Only)
Generated by `ml/compare_openmeteo_vs_nasa_power.py` (`Kharif`, `1998–2013`, 5 Karnataka + 5 Tamil Nadu finished Open-Meteo districts). **NASA POWER is strictly excluded from production statistics, caches, and `/ml` model training.**

| District | OM Rain Mean (mm) | POWER Rain Mean (mm) | Bias (mm) | Rain MAE (mm) | Rain ρ | Temp Bias (°C) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `KARNATAKA|BENGALURU RURAL` | 617.8 | 629.8 | +12.0 | 112.8 | 0.641 | +1.32 |
| `KARNATAKA|BENGALURU SOUTH` | 586.9 | 600.7 | +13.8 | 123.1 | 0.374 | +0.77 |
| `KARNATAKA|BENGALURU URBAN` | 618.3 | 629.8 | +11.6 | 124.6 | 0.515 | +1.38 |
| `KARNATAKA|CHAMARAJANAGAR` | 585.1 | 634.0 | +48.9 | 121.2 | 0.424 | +0.26 |
| `KARNATAKA|DAKSHINA KANNADA` | 2975.2 | 3223.2 | +248.0 | 374.4 | 0.759 | +2.02 |
| `TAMIL NADU|COIMBATORE` | 556.9 | 762.0 | +205.1 | 208.1 | 0.341 | -0.01 |
| `TAMIL NADU|CUDDALORE` | 589.1 | 532.4 | -56.7 | 75.3 | 0.821 | +0.06 |
| `TAMIL NADU|DHARMAPURI` | 554.9 | 560.3 | +5.4 | 74.7 | 0.653 | +0.28 |
| `TAMIL NADU|ERODE` | 699.3 | 424.3 | -275.0 | 275.0 | 0.609 | +0.66 |
| `TAMIL NADU|KANCHIPURAM` | 562.1 | 664.6 | +102.5 | 129.0 | 0.753 | +0.18 |

**Takeaway:** Large terrain-driven biases occur across rain-shadow and coastal districts (e.g., Erode `-275.0 mm`, Coimbatore `+205.1 mm`, Dakshina Kannada `+248.0 mm` / `+2.02 °C`), confirming why mixing NASA POWER (`0.5° × 0.625°`) into Open-Meteo (`0.1°`) would distort anomaly features and model calibration.

---

## 6. Historical Crop Income Bands ("What Past Seasons Paid")
- **Price Series Selection:** Official GoI **MSP / SMP / FRP** (`backend/app/data/msp_history.json`, sourced from RBI Handbook of Statistics on Indian Economy / CACP / DES / DFPD / PIB, `TODO-VERIFY`) is used instead of DES Farm Harvest Prices (FHP) because FHP is published largely as annual PDFs/query tables without a unified bulk CSV/API covering `1997–2015`.
- **Product-Basis Integrity:**
  - **Exact-basis crops (6):** `jowar` (Hybrid MSP), `ragi` (FAQ MSP), `maize` (FAQ MSP), `tur` (Whole-grain base MSP, excl. temporary harvest bonuses), `groundnut` (in-shell MSP), `sugarcane` (SMP 8.5–9.0% recovery through `2008-09`, FRP 9.5% from `2009-10` onward).
  - **Unmatched crops (2 — kept `unavailable`):** `rice` (APY reports milled rice; MSP is unhusked paddy) and `cotton` (APY reports ginned lint bales; MSP is kapas / seed cotton). No memory-derived conversion factors are used.
- **Year Alignment:** APY `year = Y` maps to GoI agricultural/crop-year MSP label `Y-(Y+1)` (`Kharif`: KMS `Y-(Y+1)`; `Sugarcane`: Oct–Sep sugar season `Y-(Y+1)`; `Rabi`: DES crop-year label `Y-(Y+1)`, noting rabi market arrivals peak in Mar–May `Y+1`).
- **Real Terms & Deflator:** Nominal historical values are deflated to constant rupees of the latest overlapping season (`2014-15`) using **OEA/RBI WPI All Commodities (`2004-05 = 100`)** (`backend/app/data/wpi_india.json`, `https://rbi.org.in/`, `TODO-VERIFY`). Bands (`min`, `median`, `max`) require **`n >= 8`** overlapping seasons with complete index coverage and are rounded to the nearest **₹100** for display; full unrounded nominal & real integer rupee values remain in the data table.
- **Unit Conversions:** `1 quintal = 100 kg`, `1 ha = 2.47105381 acres` (`1 acre = 0.40468564224 ha`).
- **Cultivation Costs (`A2+FL` / `C2`):** Not available as a verified machine-readable state-by-crop `1997–2015` series; `backend/app/data/cost_of_cultivation.json` ships empty honestly, and UI shows gross value only with **`"Costs not included"`**.
- **Data Age & Follow-Up:** Latest official district APY yield in this repo is **`2014-15`** (`2015` in select states); today's MSP (`2026-27`) is displayed **separately as reference only** and never multiplied by old yields. **Follow-up:** ingest recent state-level APY yields from DES/UPAg (`https://upag.gov.in/` / `https://desagri.gov.in/`) once verified bulk exports are available.
