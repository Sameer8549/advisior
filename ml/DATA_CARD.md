# Season-Risk ML Dataset Card (`ml/DATA_CARD.md`)

- **Built at:** `2026-12-19T07:35:07+00:00`
- **Artifact:** `ml/data/season_risk_dataset.csv.gz` (5,593 rows)
- **States with weather rows (2):** KARNATAKA, TAMIL NADU
- **Target states configured (5):** KARNATAKA, TAMIL NADU, ANDHRA PRADESH, TELANGANA, MAHARASHTRA
- **Districts matched:** **116** (in CSV with weather: **38**; unmatched: **3**)
- **Years:** `1997–2014`
- **Crops (8):** cotton, groundnut, jowar, maize, ragi, rice, sugarcane, tur
- **Seasons:** kharif, rabi, whole_year, zaid

## 0. Weather Archive Coverage & Attribution
- **Exclusive source:** `open_meteo_archive` (**Weather data by Open-Meteo.com**, CC BY 4.0, non-commercial free tier: `600/min`, `5,000/hr`, `10,000/day` weighted). NASA POWER is **never** mixed into production datasets or model training.
- Built with **38/116** finished Open-Meteo ERA5 districts (resumable checkpoint: `ml/data/ingestion_status.json`).

## 1. Sources & Licences
- **Official Yield (APY):** `data.gov.in` resource `35be999b-0208-4354-b557-f6ca9a5355de` (DES, Ministry of Agriculture & Farmers Welfare, GoI — **GODL-India**). Cotton production normalized from 170 kg bales to metric tonnes during ingestion.
- **District Centroids:** `geoBoundaries IND ADM2` (`IND-ADM2-76128533`, year 2021, **ODbL 1.0**, Pathways Data Pvt. Ltd. / `lgdirectory.gov.in`), polygon centroids computed in pure Python.
- **Historical Weather:** Open-Meteo ERA5 / ERA5-Land daily archive (`precipitation_sum`, `temperature_2m_max`, `temperature_2m_min`; overlapping yield years only for model dataset, separate 30-year climatology window; **Weather data by Open-Meteo.com**, CC BY 4.0, non-commercial free tier).
- **Soil Properties:** ISRIC SoilGrids 2.0 pre-sampled `0.10°` India grid (`backend/app/data/soil/soilgrids_india_v1.npz`, **CC BY 4.0**, Poggio et al. 2021).

## 2. Coverage by Crop

| Crop | Rows | Districts | States | Years |
| --- | ---: | ---: | ---: | --- |
| `cotton` | 556 | 37 | 2 | 1997–2014 |
| `groundnut` | 779 | 38 | 2 | 1997–2014 |
| `jowar` | 551 | 33 | 2 | 1997–2014 |
| `maize` | 859 | 37 | 2 | 1997–2014 |
| `ragi` | 845 | 35 | 2 | 1997–2014 |
| `rice` | 918 | 38 | 2 | 1997–2014 |
| `sugarcane` | 560 | 38 | 2 | 1997–2014 |
| `tur` | 525 | 36 | 2 | 1997–2014 |

## 3. Coverage by State

| State | Rows | Districts | Crops | Years |
| --- | ---: | ---: | ---: | --- |
| KARNATAKA | 2,263 | 11 | 8 | 1997–2014 |
| TAMIL NADU | 3,330 | 27 | 8 | 1997–2013 |

## 4. Missingness & Absent Features
- **`irrigated_share`:** **NOT available** in `data.gov.in` APY resource `35be999b-0208-4354-b557-f6ca9a5355de`; omitted honestly (never imputed or invented).

| Column | Missing Count | Missing % |
| --- | ---: | ---: |

## 5. Known Data Problems & Leakage Controls
- **District splits & renames:** Karnataka records use historic spellings (`DAKSHIN KANNAD`, `UTTAR KANNAD`) and post-1997/2007/2010 splits (`HAVERI`/`GADAG`←`DHARWAD`, `CHIKKABALLAPUR`←`KOLAR`, `BENGALURU SOUTH`←`BENGALURU RURAL`, `YADGIR`←`KALABURAGI`). Maharashtra includes `AHMEDNAGAR`/`BEED`/`CHHATRAPATI SAMBHAJINAGAR`/`DHARASHIV`. Each row carries `district_group` mapped to its parent district cluster so leave-district-group-out CV never leaks split pairs across folds.
- **No global detrending in CSV:** Yield anomaly targets (`yield_anomaly_pct`) and `below_normal` labels (`<= -10%`), as well as weather anomaly features (`rain_anom_pct`, `temp_anom_c`), are computed strictly inside each CV fold in `ml/train_season_risk.py`.
- **Weather & Soil grid mismatch:** District centroids represent a single point per district (`~0.1°` ERA5-Land / SoilGrids cell), which smooths micro-climate variation across large districts and coastal/ghat gradients.
- **Legacy Kaggle dataset:** `ml/data/Crop_recommendation.csv` (2,200 synthetic/lab rows, only 4 covered crops) remains solely as a documented baseline experiment and is never used for Soil Health Card requests due to unit mismatch.

## 6. Unmatched Districts Excluded (3)
`ANDHRA PRADESH|YSR KADAPA`, `TELANGANA|HYDERABAD`, `TELANGANA|WARANGAL`
