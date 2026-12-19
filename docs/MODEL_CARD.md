# Season-Risk Model Card (`docs/MODEL_CARD.md`)

- **Generated at:** `2026-12-19T06:22:33+00:00`
- **Selected Model:** `hist_gradient_boosting` (`random_state=42`, `131.0 KB`)
- **Beats Both Baselines (LOYO & LDGO):** **`False`**
- **Ranking Integration:** **Display-only** (`applied_to_ranking=false` because model did not beat both baselines in BOTH LOYO and LDGO)

## 1. Intended Use & Out-of-Scope
- **Intended use:** Estimate historical-pattern probability of a **below-normal season** (`yield >= 10% below the district's own trend`) for supported South/West Indian states and crops, paired with plain-language drivers and honest uncertainty.
- **Out-of-scope / abstention:** Automatically abstains outside trained states (KARNATAKA, TAMIL NADU), crops (cotton, groundnut, jowar, maize, ragi, rice, sugarcane, tur), years (`< 1997`), missing weather/soil, or library version mismatch.
- **Legacy Kaggle model (`ml/train.py` / `model.joblib`):** Retained strictly as a documented baseline experiment (`4` crops, synthetic/lab N-P-K-pH dataset). **Never used when farmer `soil_test` is supplied** because Kaggle NPK units do not match Soil Health Card units.

## 2. Training Data
- **Rows used:** `4,386` across `36` matched districts (`1997–2014`, minimum `6` years per district-crop-season series).
- See `ml/DATA_CARD.md` for full coverage tables, absent `irrigated_share`, and district split/rename notes.

## 3. Validation Metrics (No Random Splits)

### Leave-One-Year-Out (`LOYO`)
| Model | MAE (% pts) | R² | Precision | Recall | F1 | Brier ↓ | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `district_mean` | 23.574 | 0.0727 | 0.5348 | 0.2191 | 0.3108 | 0.2238 | 0.6139 |
| `linear_trend` | 24.361 | -0.0012 | 0.5348 | 0.2191 | 0.3108 | 0.2238 | 0.6139 |
| `random_forest` | 24.887 | -0.0878 | 0.4973 | 0.4128 | 0.4511 | 0.2307 | 0.6159 |
| `hist_gradient_boosting` | 25.398 | -0.1448 | 0.5229 | 0.1847 | 0.2730 | 0.2292 | 0.5940 |

### Leave-District-Group-Out (`LDGO`, grouped on parent district clusters)
| Model | MAE (% pts) | R² | Precision | Recall | F1 | Brier ↓ | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `district_mean` | 26.654 | -0.0437 | 0.0000 | 0.0000 | 0.0000 | 0.2357 | 0.5798 |
| `linear_trend` | 26.512 | -0.0006 | 0.0000 | 0.0000 | 0.0000 | 0.2357 | 0.5798 |
| `random_forest` | 26.500 | -0.0061 | 0.4440 | 0.5577 | 0.4944 | 0.2463 | 0.5872 |
| `hist_gradient_boosting` | 26.396 | 0.0058 | 0.4842 | 0.2892 | 0.3621 | 0.2417 | 0.5817 |

### Causal Expanding-Window Audit (`train year < val year`, `val >= 2008`)
| Model | MAE (% pts) | R² | Precision | Recall | F1 | Brier ↓ | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `district_mean` | 22.886 | 0.2463 | 0.1783 | 0.1227 | 0.1453 | 0.2098 | 0.4997 |
| `linear_trend` | 31.255 | -0.2132 | 0.1783 | 0.1227 | 0.1453 | 0.2098 | 0.4997 |
| `random_forest` | 30.969 | -0.2427 | 0.2805 | 0.2640 | 0.2720 | 0.2274 | 0.5528 |
| `hist_gradient_boosting` | 31.705 | -0.3092 | 0.2611 | 0.1093 | 0.1541 | 0.1984 | 0.5449 |

## 4. Plain Assessment vs Baselines
- LOYO Brier: `district_mean=0.2238`, `linear_trend=0.2238`, `hist_gradient_boosting=0.2292`.
- LDGO Brier: `district_mean=0.2357`, `linear_trend=0.2357`, `hist_gradient_boosting=0.2417`.
- LOYO Reg MAE: `linear_trend=24.361`, `hist_gradient_boosting=25.398`.
- LDGO Reg MAE: `linear_trend=26.512`, `hist_gradient_boosting=26.396`.

## 5. Calibration Curve (`LOYO`, Selected Model)
| Predicted Bin | Count | Mean Pred Prob | Empirical Shortfall Rate |
| --- | ---: | ---: | ---: |
| `0.0-0.1` | 35 | 0.0802 | 0.1143 |
| `0.1-0.2` | 821 | 0.1648 | 0.2753 |
| `0.2-0.3` | 1508 | 0.2491 | 0.3037 |
| `0.3-0.4` | 930 | 0.3458 | 0.3591 |
| `0.4-0.5` | 547 | 0.4440 | 0.4314 |
| `0.5-0.6` | 318 | 0.5460 | 0.5786 |
| `0.6-0.7` | 159 | 0.6454 | 0.5472 |
| `0.7-0.8` | 46 | 0.7417 | 0.3043 |
| `0.8-0.9` | 16 | 0.8260 | 0.0000 |
| `0.9-1.0` | 6 | 0.9204 | 0.0000 |

## 6. Per-State Fairness (`LOYO` & `LDGO` Selected Model)
| State | LOYO n | LOYO Brier | LOYO MAE | LDGO n | LDGO Brier | LDGO MAE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| KARNATAKA | 1986 | 0.2106 | 18.814 | 1986 | 0.2399 | 21.692 |
| TAMIL NADU | 2400 | 0.2446 | 30.846 | 2400 | 0.2432 | 30.288 |

## 7. Global SHAP Drivers (`shap.TreeExplainer`, top 10)
| Feature | Mean `|SHAP|` | Direction Corr (+ increases risk) |
| --- | ---: | ---: |
| `temp_anom_c` | 0.24962 | +0.7950 |
| `rain_total_mm` | 0.19331 | +0.6076 |
| `rain_anom_pct` | 0.17249 | -0.5310 |
| `heat_days_ge_35c` | 0.13194 | +0.8421 |
| `wet_days_ge_2_5mm` | 0.11461 | -0.7649 |
| `crop_id` | 0.11388 | -0.2630 |
| `max_dry_spell_days` | 0.08478 | +0.0594 |
| `soil_ph_unc_width` | 0.06152 | +0.8247 |
| `state` | 0.05633 | +0.7912 |
| `temp_max_p95_c` | 0.05285 | -0.6068 |

## 8. Failure Cases & Limits
- **Missing irrigation & management data:** `data.gov.in` APY lacks irrigated area share, seed variety, sowing date, and pest/disease outbreaks — shocks from pests or canal cuts cannot be explained by centroid weather + SoilGrids alone.
- **Point-centroid weather smoothing:** Coastal/Western Ghats districts (e.g., Dakshina Kannada, Udupi, Kodagu) have sharp rainfall gradients poorly captured by one centroid cell.
- **District splits & APY truncation:** Official APY series end in `2014–2015`; climate shifts and new cultivars after `2015` are outside the training distribution.

## 9. Pinned Library Versions (Refuses to Load on Mismatch)
- `scikit-learn==1.9.1`
- `numpy==2.4.6`
- `pandas==3.1.2`
- `joblib==1.6.0`
- `scipy==1.17.1`
- `shap==0.51.0` (training/explainability only)
