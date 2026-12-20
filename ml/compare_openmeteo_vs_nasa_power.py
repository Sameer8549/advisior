"""Optional diagnostic comparison: Open-Meteo ERA5 (production) vs NASA POWER AG (reference only).

STRICT ISOLATION:
- Reads ONLY finished Open-Meteo cells from ml/data/weather_cache/ (never mutates them).
- Fetches NASA POWER AG daily PRECTOTCORR, T2M_MAX, T2M_MIN in memory strictly for comparison.
- NEVER writes NASA POWER values into ml/data/weather_cache/, season_risk_dataset.csv.gz,
  production APIs, or model training.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import httpx
import numpy as np
from scipy.stats import spearmanr

REPO_ROOT = Path(__file__).resolve().parent.parent
ML_DATA_DIR = REPO_ROOT / "ml" / "data"
STATUS_PATH = ML_DATA_DIR / "ingestion_status.json"
CACHE_DIR = ML_DATA_DIR / "weather_cache"


def _seasonal_totals_om(
    daily: dict[str, list[Any]], year_min: int, year_max: int
) -> dict[int, tuple[float, float]]:
    times = daily.get("time") or []
    precs = daily.get("precipitation_sum") or []
    tmeans = daily.get("temperature_2m_mean") or []
    tmaxs = daily.get("temperature_2m_max") or []
    tmins = daily.get("temperature_2m_min") or []
    by_yr_p: dict[int, float] = {}
    by_yr_t: dict[int, list[float]] = {}
    for i, ts in enumerate(times):
        yr = int(str(ts)[:4])
        mo = int(str(ts)[5:7])
        if yr < year_min or yr > year_max or mo not in {6, 7, 8, 9, 10}:
            continue
        p = precs[i] if i < len(precs) else None
        if p is not None:
            by_yr_p[yr] = by_yr_p.get(yr, 0.0) + max(0.0, float(p))
        tm = tmeans[i] if i < len(tmeans) and tmeans[i] is not None else None
        if (
            tm is None
            and i < len(tmaxs)
            and i < len(tmins)
            and tmaxs[i] is not None
            and tmins[i] is not None
        ):
            tm = (float(tmaxs[i]) + float(tmins[i])) / 2.0
        if tm is not None:
            by_yr_t.setdefault(yr, []).append(float(tm))
    return {
        yr: (by_yr_p[yr], float(np.mean(by_yr_t[yr])))
        for yr in sorted(by_yr_p)
        if yr in by_yr_t and len(by_yr_t[yr]) >= 120
    }


def _seasonal_totals_power(
    params_json: dict[str, Any], year_min: int, year_max: int
) -> dict[int, tuple[float, float]]:
    p_map = params_json.get("PRECTOTCORR") or {}
    tx_map = params_json.get("T2M_MAX") or {}
    tn_map = params_json.get("T2M_MIN") or {}
    by_yr_p: dict[int, float] = {}
    by_yr_t: dict[int, list[float]] = {}
    for k, pr in p_map.items():
        yr = int(k[:4])
        mo = int(k[4:6])
        if yr < year_min or yr > year_max or mo not in {6, 7, 8, 9, 10}:
            continue
        if pr is not None and float(pr) > -900:
            by_yr_p[yr] = by_yr_p.get(yr, 0.0) + max(0.0, float(pr))
        tx = tx_map.get(k)
        tn = tn_map.get(k)
        if tx is not None and tn is not None and float(tx) > -900 and float(tn) > -900:
            by_yr_t.setdefault(yr, []).append((float(tx) + float(tn)) / 2.0)
    return {
        yr: (by_yr_p[yr], float(np.mean(by_yr_t[yr])))
        for yr in sorted(by_yr_p)
        if yr in by_yr_t and len(by_yr_t[yr]) >= 120
    }


def main() -> int:
    if not STATUS_PATH.is_file():
        print("ingestion_status.json not found.", file=sys.stderr)
        return 1
    status = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    done = [
        (k, v)
        for k, v in status.get("districts", {}).items()
        if v.get("status") == "done"
    ]
    ka = [item for item in done if item[0].startswith("KARNATAKA|")][:5]
    tn = [item for item in done if item[0].startswith("TAMIL NADU|")][:5]
    sample = ka + tn
    if not sample:
        print("No finished Open-Meteo districts available.", file=sys.stderr)
        return 1

    print(
        f"Comparing Open-Meteo ERA5 vs NASA POWER AG (Kharif, 1998-2013) on {len(sample)} districts:"
    )
    print(
        "| District | OM Rain Mean (mm) | POWER Rain Mean (mm) | "
        "Bias (mm) | Rain MAE (mm) | Rain ρ | Temp Bias (°C) |"
    )
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    with httpx.Client(timeout=30.0) as client:
        for dkey, info in sample:
            cf = CACHE_DIR / info["cache_file"]
            if not cf.is_file():
                continue
            om_payload = json.loads(cf.read_text(encoding="utf-8"))
            om = _seasonal_totals_om(om_payload.get("daily") or {}, 1998, 2013)
            r = client.get(
                "https://power.larc.nasa.gov/api/temporal/daily/point",
                params={
                    "parameters": "PRECTOTCORR,T2M_MAX,T2M_MIN",
                    "community": "AG",
                    "longitude": round(float(info["lon"]), 3),
                    "latitude": round(float(info["lat"]), 3),
                    "start": "19980101",
                    "end": "20131231",
                    "format": "JSON",
                },
            )
            r.raise_for_status()
            pw_params = r.json()["properties"]["parameter"]
            pw = _seasonal_totals_power(pw_params, 1998, 2013)
            yrs = sorted(set(om) & set(pw))
            if len(yrs) < 5:
                continue
            om_r = np.array([om[y][0] for y in yrs], dtype=float)
            pw_r = np.array([pw[y][0] for y in yrs], dtype=float)
            om_t = np.array([om[y][1] for y in yrs], dtype=float)
            pw_t = np.array([pw[y][1] for y in yrs], dtype=float)
            rho = float(spearmanr(om_r, pw_r).statistic)
            print(
                f"| {dkey} | {om_r.mean():.1f} | {pw_r.mean():.1f} | "
                f"{(pw_r - om_r).mean():+.1f} | {np.abs(pw_r - om_r).mean():.1f} | "
                f"{rho:.3f} | {(pw_t - om_t).mean():+.2f} |"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
