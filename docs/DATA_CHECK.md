# Data Truth Verification (`docs/DATA_CHECK.md`)

Verified directly against raw upstream Open-Meteo Archive HTTP JSON responses (`archive-api.open-meteo.com/v1/archive`), raw ingested official `data.gov.in` APY yield datasets (`backend/app/data/yield/*.json`), and `backend/app/data/msp_history.json` on `2026-12-15` using `GET /v1/insights`.

## 1. Ten Spot-Checks Against Raw Sources

| # | Metric / Block | Crop / Location | Raw Source Value | `/v1/insights` Value | Match |
| --- | --- | --- | --- | --- | --- |
| 1 | Kharif rainfall (`Jun–Oct 2020`) | `rice` · Dharwad `(15.5, 75.0)` | `1312.5 mm` (`Open-Meteo Archive` raw sum) | `1312.5 mm` | PASS |
| 2 | Kharif rainfall (`Jun–Oct 2023`) | `rice` · Dharwad `(15.5, 75.0)` | `480.3 mm` (`Open-Meteo Archive` raw sum) | `480.3 mm` | PASS |
| 3 | Kharif rainfall (`Jun–Oct 2020`) | `ragi` · Bengaluru `(13.0, 77.6)` | `1047.4 mm` (`Open-Meteo Archive` raw sum) | `1047.4 mm` | PASS |
| 4 | Kharif rainfall (`Jun–Oct 2023`) | `ragi` · Bengaluru `(13.0, 77.6)` | `470.0 mm` (`Open-Meteo Archive` raw sum) | `470.0 mm` | PASS |
| 5 | District latest yield & 5y MA (`Kharif`) | `rice` · `DHARWAD` | `2014`: `1585.5 kg/ha`, 5y MA `1159.3 kg/ha` (`rice.json`) | `2014`: `1585.5 kg/ha`, 5y MA `1159.3 kg/ha`, trend `+2.73%/yr` | PASS |
| 6 | District latest yield & 5y MA (`Kharif`) | `jowar` · `KALABURAGI` | `2014`: `1095.6 kg/ha`, 5y MA `1161.7 kg/ha` (`jowar.json`) | `2014`: `1095.6 kg/ha`, 5y MA `1161.7 kg/ha`, trend `+1.94%/yr` | PASS |
| 7 | District latest yield & 5y MA (`Kharif`) | `ragi` · `BENGALURU URBAN` | `2014`: `2801.5 kg/ha`, 5y MA `2721.2 kg/ha` (`ragi.json`) | `2014`: `2801.5 kg/ha`, 5y MA `2721.2 kg/ha`, trend `+1.96%/yr` | PASS |
| 8 | District latest yield & 5y MA (`Kharif`) | `cotton` · `RAICHUR` | `2014`: `490.2 kg/ha`, 5y MA `440.9 kg/ha` (`cotton.json`) | `2014`: `490.2 kg/ha`, 5y MA `440.9 kg/ha`, trend `+8.16%/yr` | PASS |
| 9 | Latest MSP (`2026-27`, `TODO-VERIFY`) | `rice` (Paddy Common) | `2441 INR/quintal` (`msp_history.json`) | `2441.0` (`2026-27`) | PASS |
| 10 | Latest MSP (`2026-27`, `TODO-VERIFY`) | `cotton` | `8267 INR/quintal` (`msp_history.json`) | `8267.0` (`2026-27`) | PASS |

## 2. Districts With No Yield Data (No Fabrication)

| Crop / State / District | Result `status` | `scope` | `latest_year` / `trend` | Returned `detail` |
| --- | --- | --- | --- | --- |
| `cotton` / `Karnataka` / `Udupi` | `ok` | `state` | Karnataka state aggregate | `No district APY series for UDUPI (cotton, kharif); showing KARNATAKA state aggregate.` |
| `ragi` / `Karnataka` / `Bidar` | `ok` | `state` | Karnataka state aggregate | `No district APY series for BIDAR (ragi, kharif); showing KARNATAKA state aggregate.` |
| `sugarcane` / `Delhi` / `New Delhi` | `empty` | `none` | `None` / `None` | `No official APY yield series available for sugarcane in NEW DELHI, DELHI (kharif).` |
| `rice` / `NoSuchStateXYZ` / `NoSuchDistrictXYZ` | `empty` | `none` | `None` / `None` | Empty with zero fabricated series or stats |

## 3. Provenance & Warm Latency Verification

- Every tested `/v1/insights` response included all 7 provenance entries (`open_meteo_archive`, `open_meteo_soil_forecast`, `datagovin_apy`, `msp_history`, `agmarknet_mandi`, `soil_horizons_typical`, `crop_agronomy_thresholds`), with non-empty `label_key`, `url`, `period`, `licence`, and `status` (`live`, `cached`, `static`, or `expert_review_pending`).
- Warm-cache first-byte/response timings on `GET /v1/insights`:
  - `rice` / Dharwad: cold `2156.9 ms` -> warm `60.3 ms` (`< 1500 ms` PASS)
  - `jowar` / Kalaburagi: cold `1031.9 ms` -> warm `29.1 ms` (`< 1500 ms` PASS)
  - `ragi` / Bengaluru: cold `795.0 ms` -> warm `21.1 ms` (`< 1500 ms` PASS)
  - `cotton` / Raichur: cold `1025.6 ms` -> warm `44.5 ms` (`< 1500 ms` PASS)
