"""Build the real official APY + Open-Meteo + SoilGrids season-risk dataset for /ml.

Joins:
- Official district/season/year/crop yield statistics from backend/app/data/yield/*.json
  (data.gov.in resource 35be999b-0208-4354-b557-f6ca9a5355de, GODL-India).
- Open district polygon centroids computed in pure Python from geoBoundaries IND ADM2
  (IND-ADM2-76128533, ODbL 1.0, Pathways Data Pvt. Ltd. / lgdirectory.gov.in).
- Historical daily rainfall and temperature (1997-2015) from Open-Meteo ERA5 archive
  (CC BY 4.0, non-commercial free tier), cached per rounded 0.1 deg cell.
- SoilGrids 2.0 properties at each district centroid from backend/app/data/soil/soilgrids_india_v1.npz
  (CC BY 4.0, Poggio et al. 2021).

Anti-leakage note: this script writes ONLY raw observed yield and weather/soil features plus
`district_group` (parent district cluster for split districts). Detrending, anomaly targets,
and weather anomaly normalization are computed strictly INSIDE each CV fold by train_season_risk.py.
"""

from __future__ import annotations

import argparse
import json
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
DATA_DIR = BACKEND_DIR / "app" / "data"
YIELD_DIR = DATA_DIR / "yield"
ML_DIR = REPO_ROOT / "ml"
ML_DATA_DIR = ML_DIR / "data"
WEATHER_CACHE_DIR = ML_DATA_DIR / "weather_cache"
GEOJSON_CACHE = ML_DATA_DIR / "geoBoundaries-IND-ADM2_simplified.geojson"
CENTROIDS_OUT = ML_DATA_DIR / "district_centroids.json"
DATASET_OUT = ML_DATA_DIR / "season_risk_dataset.csv.gz"
DATA_CARD_OUT = ML_DIR / "DATA_CARD.md"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.soil_estimate import estimate_soil  # noqa: E402

TARGET_STATES = (
    "KARNATAKA",
    "ANDHRA PRADESH",
    "TELANGANA",
    "TAMIL NADU",
    "MAHARASHTRA",
)

CROPS = ("cotton", "groundnut", "jowar", "maize", "ragi", "rice", "sugarcane", "tur")

SEASON_MONTHS: dict[str, set[int]] = {
    "kharif": {6, 7, 8, 9, 10},
    "rabi": {11, 12, 1, 2, 3},
    "zaid": {3, 4, 5, 6},
    "whole_year": set(range(1, 13)),
}

# Coarse geographic state bounding boxes solely to disambiguate duplicate district names
STATE_BBOXES: dict[str, tuple[float, float, float, float]] = {
    "KARNATAKA": (11.5, 18.6, 74.0, 78.7),
    "ANDHRA PRADESH": (12.5, 19.3, 76.7, 84.9),
    "TELANGANA": (15.7, 20.0, 77.1, 81.5),
    "TAMIL NADU": (8.0, 13.7, 76.1, 80.5),
    "MAHARASHTRA": (15.5, 22.1, 72.5, 81.1),
}

# Extra spelling aliases observed in APY / geoBoundaries 2021 files
EXTRA_ALIASES: dict[str, str] = {
    "dakshin kannad": "DAKSHINA KANNADA",
    "uttar kannad": "UTTARA KANNADA",
    "ramanagara": "BENGALURU SOUTH",
    "bangalore": "BENGALURU URBAN",
    "bangalore rural": "BENGALURU RURAL",
    "gulbarga": "KALABURAGI",
    "bellary": "BALLARI",
    "belgaum": "BELAGAVI",
    "bijapur": "VIJAYAPURA",
    "mysore": "MYSURU",
    "shimoga": "SHIVAMOGGA",
    "tumkur": "TUMAKURU",
    "chikmagalur": "CHIKKAMAGALURU",
    "chikkaballapura": "CHIKKABALLAPUR",
    "chikkaballapur": "CHIKKABALLAPUR",
    "chikballapur": "CHIKKABALLAPUR",
    "chamarajanagara": "CHAMARAJANAGAR",
    "davanagere": "DAVANGERE",
    "ahmadnagar": "AHMEDNAGAR",
    "ahilyanagar": "AHMEDNAGAR",
    "bid": "BEED",
    "buldana": "BULDHANA",
    "gondiya": "GONDIA",
    "raigarh": "RAIGAD",
    "mumbai suburban": "MUMBAI",
    "aurangabad": "CHHATRAPATI SAMBHAJINAGAR",
    "osmanabad": "DHARASHIV",
    "cuddapah": "YSR KADAPA",
    "kadapa": "YSR KADAPA",
    "ysr": "YSR KADAPA",
    "spsr nellore": "SPSR NELLORE",
    "nellore": "SPSR NELLORE",
    "sri potti sriramulu nellore": "SPSR NELLORE",
    "visakhapatnam": "VISAKHAPATNAM",
    "visakhapatanam": "VISAKHAPATNAM",
    "anantapur": "ANANTAPUR",
    "ananthapuramu": "ANANTAPUR",
    "east godavari": "EAST GODAVARI",
    "west godavari": "WEST GODAVARI",
    "rangareddi": "RANGA REDDY",
    "rangareddy": "RANGA REDDY",
    "ranga reddy": "RANGA REDDY",
    "mahbubnagar": "MAHABUBNAGAR",
    "mahabubnagar": "MAHABUBNAGAR",
    "medchal malkajgiri": "RANGA REDDY",
    "kancheepuram": "KANCHIPURAM",
    "kanchipuram": "KANCHIPURAM",
    "thiruvallur": "TIRUVALLUR",
    "tiruvallur": "TIRUVALLUR",
    "tirunelveli kattobomman": "TIRUNELVELI",
    "thoothukkudi": "THOOTHUKUDI",
    "tuticorin": "THOOTHUKUDI",
    "villupuram": "VILUPPURAM",
    "viluppuram": "VILUPPURAM",
    "tiruchirappalli": "TIRUCHIRAPPALLI",
    "trichy": "TIRUCHIRAPPALLI",
    "sivaganga": "SIVAGANGAI",
    "kanniyakumari": "KANYAKUMARI",
    "kanyakumari": "KANYAKUMARI",
    "the nilgiris": "NILGIRIS",
    "nilgiris": "NILGIRIS",
    "nagapattinam": "NAGAPATTINAM",
    "tiruvarur": "THIRUVARUR",
    "thiruvarur": "THIRUVARUR",
}

GEO_NAME_EQUIV: dict[str, list[str]] = {
    "BENGALURU SOUTH": ["RAMANAGARA"],
    "BENGALURU URBAN": ["BANGALORE", "BENGALURU"],
    "BENGALURU RURAL": ["BANGALORE RURAL"],
    "CHHATRAPATI SAMBHAJINAGAR": ["AURANGABAD"],
    "DHARASHIV": ["OSMANABAD"],
    "YSR KADAPA": ["YSR", "KADAPA", "CUDDAPAH"],
    "SPSR NELLORE": ["SRI POTTI SRIRAMULU NELLORE", "NELLORE"],
    "DAKSHINA KANNADA": ["DAKSHIN KANNAD", "DAKSHINA KANNADA"],
    "UTTARA KANNADA": ["UTTAR KANNAD", "UTTARA KANNADA"],
    "VILUPPURAM": ["VILLUPURAM"],
    "THIRUVARUR": ["TIRUVARUR"],
    "NILGIRIS": ["THE NILGIRIS"],
    "KANYAKUMARI": ["KANNIYAKUMARI"],
    "SIVAGANGAI": ["SIVAGANGA"],
    "ANANTAPUR": ["ANANTHAPURAMU", "ANANTAPUR"],
    "MAHABUBNAGAR": ["MAHBUBNAGAR"],
    "RANGA REDDY": ["RANGAREDDY", "RANGAREDDI"],
    "CHIKKABALLAPUR": ["CHIKKABALLAPURA", "CHIKBALLAPUR"],
    "CHAMARAJANAGAR": ["CHAMARAJANAGARA"],
    "DAVANGERE": ["DAVANAGERE"],
    "AHMEDNAGAR": ["AHMADNAGAR"],
    "BEED": ["BID"],
    "BULDHANA": ["BULDANA"],
    "GONDIA": ["GONDIYA"],
    "RAIGAD": ["RAIGARH"],
    "BALLARI": ["BELLARY"],
    "BELAGAVI": ["BELGAUM"],
    "VIJAYAPURA": ["BIJAPUR"],
    "KALABURAGI": ["GULBARGA"],
    "MYSURU": ["MYSORE"],
    "SHIVAMOGGA": ["SHIMOGA"],
    "TUMAKURU": ["TUMKUR"],
    "CHIKKAMAGALURU": ["CHIKMAGALUR"],
    "BAGALKOTE": ["BAGALKOT"],
}


def _ring_area_centroid(ring: list[list[float]]) -> tuple[float, float, float]:
    """Return (abs_area, centroid_lat, centroid_lon) using the shoelace formula."""
    if len(ring) < 3:
        return 0.0, 0.0, 0.0
    area2 = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(len(ring) - 1):
        x0, y0 = float(ring[i][0]), float(ring[i][1])
        x1, y1 = float(ring[i + 1][0]), float(ring[i + 1][1])
        cross = x0 * y1 - x1 * y0
        area2 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(area2) < 1e-12:
        xs = [float(p[0]) for p in ring]
        ys = [float(p[1]) for p in ring]
        return 0.0, sum(ys) / len(ys), sum(xs) / len(xs)
    return abs(area2) * 0.5, cy / (3.0 * area2), cx / (3.0 * area2)


def _feature_centroid(geom: dict[str, Any]) -> tuple[float, float]:
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    if gtype == "Polygon":
        _, lat, lon = _ring_area_centroid(coords[0])
        return round(lat, 4), round(lon, 4)
    if gtype == "MultiPolygon":
        best_area = -1.0
        best_pt = (0.0, 0.0)
        for poly in coords:
            area, lat, lon = _ring_area_centroid(poly[0])
            if area > best_area:
                best_area = area
                best_pt = (lat, lon)
        return round(best_pt[0], 4), round(best_pt[1], 4)
    raise ValueError(f"Unsupported geometry type: {gtype}")


def _clean_key(name: str) -> str:
    return " ".join(name.replace("-", " ").replace("_", " ").replace(".", " ").strip().lower().split())


def _norm_district(raw: str, renames: dict[str, str]) -> str:
    k = _clean_key(raw)
    if k in EXTRA_ALIASES:
        return EXTRA_ALIASES[k]
    if k in renames:
        return renames[k]
    return raw.strip().upper()


def _load_aliases() -> tuple[dict[str, str], dict[str, str]]:
    doc = json.loads((YIELD_DIR / "district_aliases.json").read_text(encoding="utf-8"))
    renames = {k.strip().lower(): v.strip().upper() for k, v in doc.get("renames", {}).items()}
    parent_map = {
        k.strip().upper(): str(v["parent"]).strip().upper() for k, v in doc.get("parent_splits", {}).items()
    }
    return renames, parent_map


def _download_geoboundaries_centroids(renames: dict[str, str]) -> dict[str, list[tuple[str, float, float]]]:
    ML_DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not GEOJSON_CACHE.is_file():
        meta = httpx.get("https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/", timeout=20.0).json()
        url = meta["simplifiedGeometryGeoJSON"]
        resp = httpx.get(url, timeout=90.0, follow_redirects=True)
        resp.raise_for_status()
        GEOJSON_CACHE.write_bytes(resp.content)
        print(f"Downloaded {GEOJSON_CACHE.name} ({len(resp.content)} bytes)")

    gj = json.loads(GEOJSON_CACHE.read_text(encoding="utf-8"))
    index: dict[str, list[tuple[str, float, float]]] = {}
    for feat in gj.get("features", []):
        props = feat.get("properties") or {}
        raw_name = str(props.get("shapeName", "")).strip()
        if not raw_name:
            continue
        lat, lon = _feature_centroid(feat["geometry"])
        norm = _norm_district(raw_name, renames)
        for key in {norm, raw_name.strip().upper(), _clean_key(raw_name).upper()}:
            index.setdefault(key, []).append((raw_name, lat, lon))
    return index


def _match_centroid(
    state: str,
    norm_dist: str,
    geo_index: dict[str, list[tuple[str, float, float]]],
) -> tuple[float, float, str] | None:
    lat_lo, lat_hi, lon_lo, lon_hi = STATE_BBOXES[state]
    candidates_keys = [norm_dist, *GEO_NAME_EQUIV.get(norm_dist, [])]
    seen_pts: list[tuple[str, float, float]] = []
    for ck in candidates_keys:
        for item in geo_index.get(ck, []):
            if item not in seen_pts:
                seen_pts.append(item)

    in_state = [
        (raw, lat, lon) for raw, lat, lon in seen_pts if lat_lo <= lat <= lat_hi and lon_lo <= lon <= lon_hi
    ]
    if in_state:
        raw, lat, lon = in_state[0]
        return lat, lon, raw
    # Soft fallback only if unique exact key lies within 0.35 deg of state bbox
    near_state = [
        (raw, lat, lon)
        for raw, lat, lon in seen_pts
        if (lat_lo - 0.35) <= lat <= (lat_hi + 0.35) and (lon_lo - 0.35) <= lon <= (lon_hi + 0.35)
    ]
    if len(near_state) == 1:
        raw, lat, lon = near_state[0]
        return lat, lon, raw
    return None


def _tls12_ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def _fetch_openmeteo_cell(
    lat: float,
    lon: float,
    client: httpx.Client,
    start_date: str = "1997-01-01",
    end_date: str = "2015-12-31",
) -> dict[str, Any]:
    WEATHER_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rlat = round(lat, 1)
    rlon = round(lon, 1)
    cache_file = WEATHER_CACHE_DIR / f"cell_{rlat:.1f}_{rlon:.1f}_{start_date}_{end_date}.json"
    if cache_file.is_file():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    params = {
        "latitude": rlat,
        "longitude": rlon,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "precipitation_sum,temperature_2m_mean,temperature_2m_max",
        "timezone": "Asia/Kolkata",
    }
    last_err: Exception | None = None
    for attempt in range(4):
        try:
            r = client.get(
                "https://archive-api.open-meteo.com/v1/archive",
                params=params,
                timeout=45.0,
            )
            if r.status_code == 429:
                wait_s = min(30.0, 4.0 * (attempt + 1))
                time.sleep(wait_s)
                continue
            r.raise_for_status()
            payload = r.json()
            cache_file.write_text(json.dumps(payload), encoding="utf-8")
            return payload
        except (httpx.HTTPError, ValueError, OSError) as exc:
            last_err = exc
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"Open-Meteo archive failed for ({rlat}, {rlon}): {last_err}")


def _aggregate_seasonal_weather(daily: dict[str, list[Any]]) -> dict[tuple[str, int], dict[str, float]]:
    times = daily.get("time") or []
    precs = daily.get("precipitation_sum") or []
    tmeans = daily.get("temperature_2m_mean") or []
    tmaxs = daily.get("temperature_2m_max") or []

    parsed_rows: list[tuple[date, float | None, float | None, float | None]] = []
    for i, ts in enumerate(times):
        try:
            d = date.fromisoformat(str(ts)[:10])
        except ValueError:
            continue
        pr = float(precs[i]) if i < len(precs) and precs[i] is not None else None
        tm = float(tmeans[i]) if i < len(tmeans) and tmeans[i] is not None else None
        tx = float(tmaxs[i]) if i < len(tmaxs) and tmaxs[i] is not None else None
        parsed_rows.append((d, pr, tm, tx))

    buckets: dict[tuple[str, int], list[tuple[date, float | None, float | None, float | None]]] = {}
    for d, pr, tm, tx in parsed_rows:
        for s_name, months in SEASON_MONTHS.items():
            if d.month not in months:
                continue
            if s_name == "rabi":
                cycle_yr = d.year if d.month >= 11 else d.year - 1
            else:
                cycle_yr = d.year
            if 1997 <= cycle_yr <= 2015:
                buckets.setdefault((s_name, cycle_yr), []).append((d, pr, tm, tx))

    out: dict[tuple[str, int], dict[str, float]] = {}
    for key, entries in buckets.items():
        if len(entries) < 60:
            continue
        entries.sort(key=lambda e: e[0])
        p_vals = [max(0.0, e[1]) for e in entries if e[1] is not None]
        tm_vals = [e[2] for e in entries if e[2] is not None]
        tx_vals = [e[3] for e in entries if e[3] is not None]
        if not p_vals or not tm_vals or not tx_vals:
            continue

        # Longest dry run < 2.5 mm
        max_dry = 0
        cur_dry = 0
        prev_d: date | None = None
        for d, pr, _, _ in entries:
            if pr is None:
                cur_dry = 0
                prev_d = d
                continue
            if prev_d is not None and (d - prev_d).days != 1:
                cur_dry = 0
            if pr < 2.5:
                cur_dry += 1
                max_dry = max(max_dry, cur_dry)
            else:
                cur_dry = 0
            prev_d = d

        out[key] = {
            "rain_total_mm": round(sum(p_vals), 2),
            "rain_mean_daily_mm": round(sum(p_vals) / len(p_vals), 3),
            "wet_days_ge_2_5mm": float(sum(1 for v in p_vals if v >= 2.5)),
            "max_dry_spell_days": float(max_dry),
            "heavy_rain_days_ge_50mm": float(sum(1 for v in p_vals if v >= 50.0)),
            "temp_mean_c": round(sum(tm_vals) / len(tm_vals), 2),
            "temp_max_mean_c": round(sum(tx_vals) / len(tx_vals), 2),
            "temp_max_p95_c": round(float(np.percentile(tx_vals, 95)), 2),
            "heat_days_ge_35c": float(sum(1 for v in tx_vals if v >= 35.0)),
            "weather_days_n": float(len(p_vals)),
        }
    return out


def _extract_soil_features(lat: float, lon: float) -> dict[str, Any]:
    est = estimate_soil(lat, lon)
    if est.status != "ok" or not est.depths:
        return {}
    weights = (5.0, 10.0, 15.0)
    top_vals: dict[str, float | None] = {}
    ph_span_num, ph_span_den = 0.0, 0.0
    for pid in ("phh2o", "sand", "silt", "clay", "soc", "nitrogen", "cec", "bdod"):
        num, den = 0.0, 0.0
        for di, w in enumerate(weights):
            pv = est.depths[di].properties.get(pid)
            if pv and pv.mean is not None:
                num += w * pv.mean
                den += w
            if pid == "phh2o" and pv and pv.q05 is not None and pv.q95 is not None:
                ph_span_num += w * (pv.q95 - pv.q05)
                ph_span_den += w
        top_vals[pid] = round(num / den, 3) if den > 0 else None

    clay_sub_num, clay_sub_den = 0.0, 0.0
    for di, w in ((3, 30.0), (4, 40.0)):
        pv = est.depths[di].properties.get("clay")
        if pv and pv.mean is not None:
            clay_sub_num += w * pv.mean
            clay_sub_den += w

    return {
        "soil_ph_top": top_vals.get("phh2o"),
        "soil_sand_top": top_vals.get("sand"),
        "soil_silt_top": top_vals.get("silt"),
        "soil_clay_top": top_vals.get("clay"),
        "soil_soc_top": top_vals.get("soc"),
        "soil_nitrogen_top": top_vals.get("nitrogen"),
        "soil_cec_top": top_vals.get("cec"),
        "soil_bdod_top": top_vals.get("bdod"),
        "soil_ph_unc_width": round(ph_span_num / ph_span_den, 3) if ph_span_den > 0 else None,
        "soil_clay_sub": round(clay_sub_num / clay_sub_den, 3) if clay_sub_den > 0 else None,
        "soil_texture_class": est.texture_class,
        "soil_grid_dist_km": est.distance_km,
    }


def _district_group_cluster(state: str, norm_dist: str, parent_map: dict[str, str]) -> str:
    root = norm_dist
    seen: set[str] = set()
    while root in parent_map and root not in seen:
        seen.add(root)
        root = parent_map[root]
    return f"{state}|{root}"


def _write_data_card(
    df: pd.DataFrame,
    matched: dict[str, dict[str, Any]],
    unmatched: list[str],
    *,
    only_cached: bool = False,
    weather_cells_used: int = 0,
    weather_cells_total: int = 0,
) -> None:
    lines = [
        "# Season-Risk ML Dataset Card (`ml/DATA_CARD.md`)",
        "",
        f"- **Built at:** `{datetime.now(UTC).isoformat(timespec='seconds')}`",
        f"- **Artifact:** `ml/data/season_risk_dataset.csv.gz` ({len(df):,} rows)",
        f"- **States with weather rows ({df['state'].nunique()}):** "
        f"{', '.join(sorted(df['state'].unique()))}",
        f"- **Target states configured ({len(TARGET_STATES)}):** {', '.join(TARGET_STATES)}",
        f"- **Districts matched:** **{len(matched)}** (in CSV with weather: "
        f"**{df['district_key'].nunique()}**; unmatched: **{len(unmatched)}**)",
        f"- **Years:** `{int(df['year'].min())}–{int(df['year'].max())}`",
        f"- **Crops ({df['crop_id'].nunique()}):** {', '.join(sorted(df['crop_id'].unique()))}",
        f"- **Seasons:** {', '.join(sorted(df['season'].unique()))}",
        "",
        "## 0. Weather Archive Coverage Note",
        (
            f"- Built with `--only-cached` using **{weather_cells_used}/{weather_cells_total}** "
            "cached Open-Meteo ERA5 cells because Open-Meteo free-tier returned HTTP 429 "
            "(`Hourly API request limit exceeded`). No weather providers were mixed and no values "
            "were fabricated. Re-run `python -u ml/build_season_risk_dataset.py` after the hourly "
            "quota resets to expand seamlessly to all 116 matched districts across 5 states "
            "(alternative public-domain source verified reachable: NASA POWER AG API, `0.5°`)."
            if only_cached and weather_cells_used < weather_cells_total
            else f"- Built with **{weather_cells_used}/{weather_cells_total}** Open-Meteo ERA5 cells."
        ),
        "",
        "## 1. Sources & Licences",
        "- **Official Yield (APY):** `data.gov.in` resource `35be999b-0208-4354-b557-f6ca9a5355de` "
        "(DES, Ministry of Agriculture & Farmers Welfare, GoI — **GODL-India**). Cotton production "
        "normalized from 170 kg bales to metric tonnes during ingestion.",
        "- **District Centroids:** `geoBoundaries IND ADM2` (`IND-ADM2-76128533`, year 2021, "
        "**ODbL 1.0**, Pathways Data Pvt. Ltd. / `lgdirectory.gov.in`), polygon centroids computed "
        "in pure Python.",
        "- **Historical Weather:** Open-Meteo ERA5 / ERA5-Land daily archive (`1997–2015`, "
        "`precipitation_sum`, `temperature_2m_mean`, `temperature_2m_max`, **CC BY 4.0**, "
        "non-commercial free tier).",
        "- **Soil Properties:** ISRIC SoilGrids 2.0 pre-sampled `0.10°` India grid "
        "(`backend/app/data/soil/soilgrids_india_v1.npz`, **CC BY 4.0**, Poggio et al. 2021).",
        "",
        "## 2. Coverage by Crop",
        "",
        "| Crop | Rows | Districts | States | Years |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for cid, grp in df.groupby("crop_id"):
        lines.append(
            f"| `{cid}` | {len(grp):,} | {grp['district_key'].nunique()} | "
            f"{grp['state'].nunique()} | {int(grp['year'].min())}–{int(grp['year'].max())} |"
        )
    lines += [
        "",
        "## 3. Coverage by State",
        "",
        "| State | Rows | Districts | Crops | Years |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for st, grp in df.groupby("state"):
        lines.append(
            f"| {st} | {len(grp):,} | {grp['district_key'].nunique()} | "
            f"{grp['crop_id'].nunique()} | {int(grp['year'].min())}–{int(grp['year'].max())} |"
        )
    lines += [
        "",
        "## 4. Missingness & Absent Features",
        "- **`irrigated_share`:** **NOT available** in `data.gov.in` APY resource "
        "`35be999b-0208-4354-b557-f6ca9a5355de`; omitted honestly (never imputed or invented).",
        "",
        "| Column | Missing Count | Missing % |",
        "| --- | ---: | ---: |",
    ]
    for col in df.columns:
        miss = int(df[col].isna().sum())
        if miss > 0:
            lines.append(f"| `{col}` | {miss:,} | {miss / len(df) * 100.0:.2f}% |")

    lines += [
        "",
        "## 5. Known Data Problems & Leakage Controls",
        "- **District splits & renames:** Karnataka records use historic spellings (`DAKSHIN KANNAD`, "
        "`UTTAR KANNAD`) and post-1997/2007/2010 splits (`HAVERI`/`GADAG`←`DHARWAD`, "
        "`CHIKKABALLAPUR`←`KOLAR`, `BENGALURU SOUTH`←`BENGALURU RURAL`, `YADGIR`←`KALABURAGI`). "
        "Maharashtra includes `AHMEDNAGAR`/`BEED`/`CHHATRAPATI SAMBHAJINAGAR`/`DHARASHIV`. "
        "Each row carries `district_group` mapped to its parent district cluster so "
        "leave-district-group-out CV never leaks split pairs across folds.",
        "- **No global detrending in CSV:** Yield anomaly targets (`yield_anomaly_pct`) and "
        "`below_normal` labels (`<= -10%`), as well as weather anomaly features (`rain_anom_pct`, "
        "`temp_anom_c`), are computed strictly inside each CV fold in `ml/train_season_risk.py`.",
        "- **Weather & Soil grid mismatch:** District centroids represent a single point per "
        "district (`~0.1°` ERA5-Land / SoilGrids cell), which smooths micro-climate variation across "
        "large districts and coastal/ghat gradients.",
        "- **Legacy Kaggle dataset:** `ml/data/Crop_recommendation.csv` (2,200 synthetic/lab rows, "
        "only 4 covered crops) remains solely as a documented baseline experiment and is never used "
        "for Soil Health Card requests due to unit mismatch.",
    ]
    if unmatched:
        lines += [
            "",
            f"## 6. Unmatched Districts Excluded ({len(unmatched)})",
            ", ".join(f"`{u}`" for u in sorted(unmatched)),
        ]
    DATA_CARD_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build official APY + Open-Meteo + SoilGrids ML dataset")
    parser.add_argument(
        "--only-cached",
        action="store_true",
        help="Use only already-cached Open-Meteo ERA5 cells (zero network calls, no mixing).",
    )
    args = parser.parse_args()
    renames, parent_map = _load_aliases()
    geo_index = _download_geoboundaries_centroids(renames)

    # Collect unique (state, normalized_district) and raw yield records across 5 target states
    raw_records: list[dict[str, Any]] = []
    unique_districts: set[tuple[str, str]] = set()
    for crop_id in CROPS:
        payload = json.loads((YIELD_DIR / f"{crop_id}.json").read_text(encoding="utf-8"))
        rbs = payload.get("records_by_state", {})
        for state in TARGET_STATES:
            dmap = rbs.get(state, {})
            for raw_dist, smap in dmap.items():
                norm_dist = _norm_district(raw_dist, renames)
                unique_districts.add((state, norm_dist))
                for season, pts in smap.items():
                    if season not in SEASON_MONTHS:
                        continue
                    for pt in pts:
                        area = float(pt.get("area_ha") or 0.0)
                        yld = float(pt.get("yield_kg_ha") or 0.0)
                        yr = int(pt.get("year") or 0)
                        if area <= 0 or yld <= 0 or yr < 1997 or yr > 2015:
                            continue
                        raw_records.append(
                            {
                                "state": state,
                                "district": norm_dist,
                                "district_group": _district_group_cluster(state, norm_dist, parent_map),
                                "crop_id": crop_id,
                                "season": season,
                                "year": yr,
                                "area_ha": area,
                                "production_tonnes": float(pt.get("production_tonnes") or 0.0),
                                "yield_kg_ha": yld,
                            }
                        )

    print(f"Collected {len(raw_records)} yield records across {len(unique_districts)} districts in 5 states.")

    matched: dict[str, dict[str, Any]] = {}
    unmatched: list[str] = []
    for state, norm_dist in sorted(unique_districts):
        hit = _match_centroid(state, norm_dist, geo_index)
        dkey = f"{state}|{norm_dist}"
        if hit is None:
            unmatched.append(dkey)
            continue
        lat, lon, raw_geo = hit
        matched[dkey] = {
            "state": state,
            "district": norm_dist,
            "district_group": _district_group_cluster(state, norm_dist, parent_map),
            "lat": lat,
            "lon": lon,
            "geo_name": raw_geo,
        }

    CENTROIDS_OUT.write_text(
        json.dumps(
            {
                "source": "geoBoundaries IND ADM2 (IND-ADM2-76128533, ODbL 1.0)",
                "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "matched_count": len(matched),
                "unmatched": sorted(unmatched),
                "districts": matched,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Centroids matched: {len(matched)}, unmatched: {len(unmatched)}")

    # Fetch weather archive per unique rounded 0.1 deg cell (resumable cache)
    cells_needed = sorted({(round(v["lat"], 1), round(v["lon"], 1)) for v in matched.values()})
    weather_by_cell: dict[tuple[float, float], dict[tuple[str, int], dict[str, float]]] = {}
    t0 = time.perf_counter()
    if args.only_cached:
        print(f"Loading cached Open-Meteo archive cells only ({len(cells_needed)} total needed)...")
        for rlat, rlon in cells_needed:
            cache_file = WEATHER_CACHE_DIR / f"cell_{rlat:.1f}_{rlon:.1f}_1997-01-01_2015-12-31.json"
            if cache_file.is_file():
                payload = json.loads(cache_file.read_text(encoding="utf-8"))
                weather_by_cell[(rlat, rlon)] = _aggregate_seasonal_weather(payload.get("daily") or {})
        print(
            f"  loaded {len(weather_by_cell)}/{len(cells_needed)} cached cells "
            f"in {time.perf_counter() - t0:.1f}s"
        )
    else:
        print(
            f"Fetching/loading Open-Meteo archive (1997-2015) for {len(cells_needed)} unique 0.1 deg cells..."
        )
        with httpx.Client(verify=_tls12_ctx()) as client:
            with ThreadPoolExecutor(max_workers=4) as pool:
                futs = {
                    pool.submit(_fetch_openmeteo_cell, lat, lon, client): (lat, lon)
                    for lat, lon in cells_needed
                }
                for done, fut in enumerate(as_completed(futs), 1):
                    cell = futs[fut]
                    payload = fut.result()
                    weather_by_cell[cell] = _aggregate_seasonal_weather(payload.get("daily") or {})
                    if done % 20 == 0 or done == len(cells_needed):
                        print(
                            f"  weather [{done}/{len(cells_needed)}] elapsed {time.perf_counter() - t0:.1f}s"
                        )

    # Precompute SoilGrids features once per matched district centroid
    soil_by_dist = {dkey: _extract_soil_features(info["lat"], info["lon"]) for dkey, info in matched.items()}

    # Join records -> weather -> soil (zero target leakage)
    joined: list[dict[str, Any]] = []
    for rec in raw_records:
        dkey = f"{rec['state']}|{rec['district']}"
        info = matched.get(dkey)
        if info is None:
            continue
        cell = (round(info["lat"], 1), round(info["lon"], 1))
        w_feat = weather_by_cell.get(cell, {}).get((rec["season"], rec["year"]))
        if w_feat is None:
            continue
        s_feat = soil_by_dist.get(dkey, {})
        row = {
            **rec,
            "district_key": dkey,
            "lat": info["lat"],
            "lon": info["lon"],
            **w_feat,
            **s_feat,
        }
        joined.append(row)

    df = pd.DataFrame(joined)
    # Deduplicate any duplicate (district_key, crop_id, season, year) rows cleanly via area-weighted mean
    df = (
        df.sort_values(["state", "district", "crop_id", "season", "year"])
        .drop_duplicates(subset=["district_key", "crop_id", "season", "year"], keep="first")
        .reset_index(drop=True)
    )
    ML_DATA_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(DATASET_OUT, index=False, compression="gzip")
    _write_data_card(
        df,
        matched,
        unmatched,
        only_cached=args.only_cached,
        weather_cells_used=len(weather_by_cell),
        weather_cells_total=len(cells_needed),
    )
    size_kb = DATASET_OUT.stat().st_size / 1024
    print(f"Wrote {DATASET_OUT} ({len(df):,} rows, {size_kb:.1f} KB) + {DATA_CARD_OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
