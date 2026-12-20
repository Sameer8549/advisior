"""Historical climate, dry-spell, official yield, price, and soil-profile insights service."""

from __future__ import annotations

import asyncio
import json
import math
import time
from datetime import UTC, date, datetime
from functools import lru_cache
from typing import Any

from fastapi import HTTPException

from app.config import DATA_DIR, Settings
from app.providers.base import ProviderError
from app.providers.openmeteo import OpenMeteoArchiveData, OpenMeteoForecastData
from app.providers.registry import ProviderRegistry
from app.schemas import (
    CropRainfallNeed,
    CropRootDepth,
    DrySpellsBlock,
    InsightProvenance,
    InsightsRequest,
    InsightsResponse,
    InsightTakeaway,
    LangCode,
    LatestMandiSnapshot,
    MonthlyRainSummary,
    MonthlyRainYearPoint,
    MspHistoryPoint,
    PriceInsightsBlock,
    RainAdequacyCounts,
    RainHistoryBlock,
    Season,
    SeasonalDrySpellPoint,
    SeasonalRainPoint,
    SoilDepthMetric,
    SoilGridDepthEstimate,
    SoilGridQuantileValue,
    SoilHorizonItem,
    SoilProfileBlock,
    SpearmanCorrelation,
    YieldInsightsBlock,
    YieldRecordSummary,
    YieldYearPoint,
)
from app.services.income_history import compute_income_history
from app.services.mandi import get_mandi_prices
from app.services.season_risk import (
    extract_latest_seasonal_weather,
    extract_soil_features_for_point,
    get_season_risk_service,
)
from app.services.soil_estimate import estimate_soil
from app.services.weather import SEASON_MONTHS

CROPS_PATH = DATA_DIR / "crops.json"
REASONS_PATH = DATA_DIR / "reasons.json"
SOIL_PROFILES_PATH = DATA_DIR / "soil_profiles.json"
MSP_HISTORY_PATH = DATA_DIR / "msp_history.json"
YIELD_DIR = DATA_DIR / "yield"
DISTRICT_ALIASES_PATH = YIELD_DIR / "district_aliases.json"

OPENMETEO_ARCHIVE_RESOLUTION = "ERA5-Land (~9 km / ~0.1 deg) & ERA5 (~25 km) reanalysis"

SOIL_MOISTURE_LAYERS: list[tuple[str, str]] = [
    ("0-1 cm", "soil_moisture_0_to_1cm"),
    ("1-3 cm", "soil_moisture_1_to_3cm"),
    ("3-9 cm", "soil_moisture_3_to_9cm"),
    ("9-27 cm", "soil_moisture_9_to_27cm"),
    ("27-81 cm", "soil_moisture_27_to_81cm"),
]

SOIL_TEMPERATURE_LAYERS: list[tuple[str, str]] = [
    ("0 cm", "soil_temperature_0cm"),
    ("6 cm", "soil_temperature_6cm"),
    ("18 cm", "soil_temperature_18cm"),
    ("54 cm", "soil_temperature_54cm"),
]

STATE_NORMALIZATION: dict[str, str] = {
    "orissa": "ODISHA",
    "uttaranchal": "UTTARAKHAND",
    "pondicherry": "PUDUCHERRY",
}


@lru_cache(maxsize=1)
def _load_crops_by_id() -> dict[str, dict[str, Any]]:
    raw = json.loads(CROPS_PATH.read_text(encoding="utf-8"))
    return {str(c["id"]).lower(): c for c in raw.get("crops", []) if "id" in c}


@lru_cache(maxsize=1)
def _load_reasons() -> dict[str, Any]:
    return json.loads(REASONS_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_soil_profiles() -> dict[str, Any]:
    if not SOIL_PROFILES_PATH.is_file():
        return {}
    return json.loads(SOIL_PROFILES_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_msp_history() -> dict[str, Any]:
    if not MSP_HISTORY_PATH.is_file():
        return {}
    return json.loads(MSP_HISTORY_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_district_renames() -> dict[str, str]:
    if not DISTRICT_ALIASES_PATH.is_file():
        return {}
    data = json.loads(DISTRICT_ALIASES_PATH.read_text(encoding="utf-8"))
    return {k.strip().lower(): v.strip().upper() for k, v in data.get("renames", {}).items()}


@lru_cache(maxsize=8)
def _load_yield_crop_file(crop_id: str) -> dict[str, Any] | None:
    path = YIELD_DIR / f"{crop_id.lower()}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_state_name(state: str) -> str:
    cleaned = " ".join((state or "").strip().split())
    return STATE_NORMALIZATION.get(cleaned.lower(), cleaned.upper())


def normalize_district_name(district: str) -> str:
    cleaned = " ".join((district or "").strip().split())
    renames = _load_district_renames()
    return renames.get(cleaned.lower(), cleaned.upper())


def compute_percentile(sorted_vals: list[float], q: float) -> float:
    """Linearly interpolated quantile matching standard statistical / NumPy definition."""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 2)
    pos = q * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return round(sorted_vals[lo], 2)
    frac = pos - lo
    val = sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])
    return round(val, 2)


def _average_ranks(values: list[float]) -> list[float]:
    """Assign 1-based average ranks cleanly handling ties."""
    n = len(values)
    indexed = sorted(range(n), key=lambda i: values[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and values[indexed[j]] == values[indexed[i]]:
            j += 1
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[indexed[k]] = avg_rank
        i = j
    return ranks


def compute_spearman_rho(xs: list[float], ys: list[float]) -> float | None:
    """Compute tie-aware Spearman rank correlation rho in [-1, 1], or None if degenerate."""
    n = len(xs)
    if n != len(ys) or n < 2:
        return None
    rx = _average_ranks(xs)
    ry = _average_ranks(ys)
    mean_rx = sum(rx) / n
    mean_ry = sum(ry) / n
    num = sum((a - mean_rx) * (b - mean_ry) for a, b in zip(rx, ry, strict=True))
    den_x = math.sqrt(sum((a - mean_rx) ** 2 for a in rx))
    den_y = math.sqrt(sum((b - mean_ry) ** 2 for b in ry))
    if den_x == 0.0 or den_y == 0.0:
        return None
    return round(max(-1.0, min(1.0, num / (den_x * den_y))), 4)


def compute_seasonal_rain_and_dry_spells(
    archive: OpenMeteoArchiveData,
    *,
    season: Season,
    start_year: int,
    end_year: int,
    dry_threshold_mm: float = 2.5,
    rain_min_mm: float | None = None,
    rain_max_mm: float | None = None,
    dry_tolerance_days: int | None = None,
) -> tuple[list[SeasonalRainPoint], list[SeasonalDrySpellPoint]]:
    """Compute per-season total rainfall and longest consecutive <2.5mm dry-spell runs."""
    times = archive.daily.get("time") or []
    precips = archive.daily.get("precipitation_sum") or []
    target_months = SEASON_MONTHS[season]

    daily_by_season: dict[int, list[tuple[date, float]]] = {}
    for idx, dt_str in enumerate(times):
        raw_p = precips[idx] if idx < len(precips) else None
        if raw_p is None:
            continue
        try:
            p_val = max(0.0, float(raw_p))
            parsed = date.fromisoformat(str(dt_str)[:10])
        except (TypeError, ValueError):
            continue
        if parsed.month not in target_months:
            continue
        if season == Season.RABI:
            cycle_year = parsed.year if parsed.month >= 11 else parsed.year - 1
            if cycle_year < start_year or cycle_year >= end_year:
                continue
        else:
            cycle_year = parsed.year
            if cycle_year < start_year or cycle_year > end_year:
                continue
        daily_by_season.setdefault(cycle_year, []).append((parsed, p_val))

    rain_points: list[SeasonalRainPoint] = []
    dry_points: list[SeasonalDrySpellPoint] = []

    for yr in sorted(daily_by_season):
        entries = sorted(daily_by_season[yr], key=lambda item: item[0])
        total_mm = round(sum(p for _, p in entries), 1)
        if rain_min_mm is not None and total_mm < rain_min_mm:
            adequacy: str = "short"
        elif rain_max_mm is not None and total_mm > rain_max_mm:
            adequacy = "excess"
        else:
            adequacy = "adequate"
        rain_points.append(SeasonalRainPoint(year=yr, total_mm=total_mm, adequacy=adequacy))  # type: ignore[arg-type]

        max_run = 0
        cur_run = 0
        prev_date: date | None = None
        for d, p_val in entries:
            if prev_date is not None and (d - prev_date).days != 1:
                cur_run = 0
            if p_val < dry_threshold_mm:
                cur_run += 1
                if cur_run > max_run:
                    max_run = cur_run
            else:
                cur_run = 0
            prev_date = d

        exceeded = bool(dry_tolerance_days is not None and max_run > dry_tolerance_days)
        dry_points.append(
            SeasonalDrySpellPoint(
                year=yr,
                max_consecutive_dry_days=max_run,
                exceeded_tolerance=exceeded,
            )
        )

    return rain_points, dry_points


def compute_monthly_rainfall(
    archive: OpenMeteoArchiveData,
    *,
    start_year: int,
    end_year: int,
) -> list[MonthlyRainSummary]:
    """Aggregate Open-Meteo daily rainfall into Jan-Dec monthly means and per-year totals."""
    times = archive.daily.get("time") or []
    precips = archive.daily.get("precipitation_sum") or []
    totals_by_month_year: dict[int, dict[int, float]] = {m: {} for m in range(1, 13)}

    for idx, dt_str in enumerate(times):
        raw_p = precips[idx] if idx < len(precips) else None
        if raw_p is None:
            continue
        try:
            p_val = max(0.0, float(raw_p))
            parsed = date.fromisoformat(str(dt_str)[:10])
        except (TypeError, ValueError):
            continue
        if parsed.year < start_year or parsed.year > end_year:
            continue
        bucket = totals_by_month_year[parsed.month]
        bucket[parsed.year] = bucket.get(parsed.year, 0.0) + p_val

    summaries: list[MonthlyRainSummary] = []
    for month in range(1, 13):
        yr_map = totals_by_month_year[month]
        year_pts = [MonthlyRainYearPoint(year=yr, total_mm=round(yr_map[yr], 1)) for yr in sorted(yr_map)]
        n = len(year_pts)
        mean_val = round(sum(pt.total_mm for pt in year_pts) / n, 1) if n > 0 else 0.0
        wet_c = sum(1 for pt in year_pts if pt.total_mm >= 5.0)
        summaries.append(
            MonthlyRainSummary(
                month=month,
                mean_mm=mean_val,
                wet_years=wet_c,
                total_years=n,
                years=year_pts,
            )
        )
    return summaries


def compute_yield_statistics(
    series: list[YieldYearPoint],
    rain_by_year: dict[int, float] | None = None,
) -> dict[str, Any]:
    """Compute moving average, linear trend (%/yr), CV%, extremes, and Spearman rho."""
    ordered = sorted(series, key=lambda p: p.year)
    n = len(ordered)
    if n == 0:
        return {
            "latest_year": None,
            "moving_avg_5y_kg_ha": None,
            "linear_trend_pct_per_year": None,
            "n_years": 0,
            "variability_cv_pct": None,
            "best_year": None,
            "worst_year": None,
            "spearman_vs_rain": None,
        }

    latest_pt = ordered[-1]
    latest_summary = YieldRecordSummary(
        year=latest_pt.year,
        yield_kg_ha=latest_pt.yield_kg_ha,
        area_ha=latest_pt.area_ha,
        production_tonnes=latest_pt.production_tonnes,
    )
    tail_5 = ordered[-5:]
    moving_avg_5y = round(sum(p.yield_kg_ha for p in tail_5) / len(tail_5), 1)

    ys = [p.yield_kg_ha for p in ordered]
    xs = [float(p.year) for p in ordered]
    mean_y = sum(ys) / n
    mean_x = sum(xs) / n

    linear_trend_pct: float | None = None
    cv_pct: float | None = None
    if n >= 2 and mean_y > 0.0:
        sxx = sum((x - mean_x) ** 2 for x in xs)
        sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
        if sxx > 0.0:
            slope = sxy / sxx
            linear_trend_pct = round((slope / mean_y) * 100.0, 2)
        var = sum((y - mean_y) ** 2 for y in ys) / (n - 1)
        cv_pct = round((math.sqrt(var) / mean_y) * 100.0, 2)

    best_pt = max(ordered, key=lambda p: p.yield_kg_ha)
    worst_pt = min(ordered, key=lambda p: p.yield_kg_ha)

    spearman: SpearmanCorrelation | None = None
    if rain_by_year is not None:
        overlap = [(p.yield_kg_ha, rain_by_year[p.year]) for p in ordered if p.year in rain_by_year]
        overlap_n = len(overlap)
        if overlap_n >= 10:
            rho = compute_spearman_rho(
                [item[0] for item in overlap],
                [item[1] for item in overlap],
            )
            spearman = SpearmanCorrelation(
                rho=rho,
                n=overlap_n,
                label="association, not cause",
                note="Spearman rank correlation over overlapping seasons (association, not cause).",
            )
        else:
            spearman = SpearmanCorrelation(
                rho=None,
                n=overlap_n,
                label="association, not cause",
                note=f"Insufficient overlapping seasons (n={overlap_n} < 10) for Spearman correlation.",
            )

    return {
        "latest_year": latest_summary,
        "moving_avg_5y_kg_ha": moving_avg_5y,
        "linear_trend_pct_per_year": linear_trend_pct,
        "n_years": n,
        "variability_cv_pct": cv_pct,
        "best_year": YieldRecordSummary(year=best_pt.year, yield_kg_ha=best_pt.yield_kg_ha),
        "worst_year": YieldRecordSummary(year=worst_pt.year, yield_kg_ha=worst_pt.yield_kg_ha),
        "spearman_vs_rain": spearman,
    }


def _coord_grid_key(lat: float, lon: float) -> str:
    """Round coordinates to 0.1 degrees (~11 km) for long-term archive caching."""
    return f"{round(lat, 1):.1f},{round(lon, 1):.1f}"


def _coord_fc_key(lat: float, lon: float) -> str:
    return f"{round(lat, 2):.2f},{round(lon, 2):.2f}"


_ARCHIVE_INFLIGHT: dict[tuple[int, str], asyncio.Task[tuple[Any, ...]]] = {}
INSIGHTS_BLOCK_DEADLINE_SECONDS = 20.0
NEG_CACHE_MIN_SECONDS = 10.0
NEG_CACHE_MAX_SECONDS = 60.0


async def _fetch_archive_upstream(
    *,
    grid_lat: float,
    grid_lon: float,
    start_str: str,
    end_str: str,
    cache_key: str,
    neg_key: str,
    registry: ProviderRegistry,
    cache: dict[str, tuple[float, Any]] | None,
    storage: Any | None,
) -> tuple[OpenMeteoArchiveData | None, str, bool, float, str, int | None, str]:
    deadline_at = time.monotonic() + INSIGHTS_BLOCK_DEADLINE_SECONDS
    try:
        start_y = int(start_str[:4])
        end_y = int(end_str[:4])
        temp_start_y = max(start_y, end_y - 1)
        temp_start_str = f"{temp_start_y}-01-01"

        async def _fetch_precip() -> Any:
            rem = max(1.0, deadline_at - time.monotonic())
            return await registry.open_meteo.archive_daily(
                grid_lat,
                grid_lon,
                start_date=start_str,
                end_date=end_str,
                daily="precipitation_sum",
                deadline_s=min(19.0, rem),
            )

        async def _fetch_recent_temps() -> Any:
            try:
                rem = max(1.0, deadline_at - time.monotonic())
                return await registry.open_meteo.archive_daily(
                    grid_lat,
                    grid_lon,
                    start_date=temp_start_str,
                    end_date=end_str,
                    daily="temperature_2m_mean,temperature_2m_max",
                    deadline_s=min(8.0, rem),
                )
            except ProviderError:
                return None

        precip_res, temp_res = await asyncio.gather(_fetch_precip(), _fetch_recent_temps())
        p_daily = precip_res.data.daily or {}
        merged_times = [str(dt_raw) for dt_raw in (p_daily.get("time") or [])]
        raw_precip = p_daily.get("precipitation_sum") or []
        merged_precip = [raw_precip[i] if i < len(raw_precip) else None for i in range(len(merged_times))]

        temp_map_mean: dict[str, float | None] = {}
        temp_map_max: dict[str, float | None] = {}
        if temp_res is not None:
            t_daily = temp_res.data.daily or {}
            t_times = t_daily.get("time") or []
            t_means = t_daily.get("temperature_2m_mean") or []
            t_maxs = t_daily.get("temperature_2m_max") or []
            for idx, dt_raw in enumerate(t_times):
                ds = str(dt_raw)
                if idx < len(t_means) and t_means[idx] is not None:
                    temp_map_mean[ds] = t_means[idx]
                if idx < len(t_maxs) and t_maxs[idx] is not None:
                    temp_map_max[ds] = t_maxs[idx]

        merged_daily: dict[str, Any] = {"time": merged_times, "precipitation_sum": merged_precip}
        if temp_map_mean:
            merged_daily["temperature_2m_mean"] = [temp_map_mean.get(dt) for dt in merged_times]
        if temp_map_max:
            merged_daily["temperature_2m_max"] = [temp_map_max.get(dt) for dt in merged_times]

        first = precip_res.data
        merged_data = OpenMeteoArchiveData(
            latitude=first.latitude,
            longitude=first.longitude,
            timezone=first.timezone,
            daily=merged_daily,
        )
        fetched_at = precip_res.fetched_at.isoformat()
        now_mono = time.monotonic()
        if cache is not None:
            cache.pop(neg_key, None)
            cache[cache_key] = (now_mono, (merged_data, fetched_at))
        if storage is not None and hasattr(storage, "set_archive_cache"):
            storage.set_archive_cache(cache_key, merged_data.model_dump_json(), fetched_at)
        return merged_data, fetched_at, False, 0.0, "", None, "ok"
    except ProviderError as exc:
        now_iso = datetime.now(UTC).isoformat()
        if exc.code == "rate_limited":
            retry_s = int(
                max(
                    NEG_CACHE_MIN_SECONDS,
                    min(NEG_CACHE_MAX_SECONDS, round(exc.retry_after_s or 15.0)),
                )
            )
            if cache is not None:
                cache[neg_key] = (time.monotonic() + retry_s, (retry_s, exc.message))
            return None, now_iso, False, 0.0, exc.message, retry_s, "rate_limited"
        return None, now_iso, False, 0.0, exc.message, None, "unavailable"


async def _fetch_archive_cached(
    lat: float,
    lon: float,
    *,
    start_str: str,
    end_str: str,
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None,
    storage: Any | None,
) -> tuple[OpenMeteoArchiveData | None, str, bool, float, str, int | None, str]:
    grid_lat = round(lat, 1)
    grid_lon = round(lon, 1)
    cache_key = f"insights_archive:{_coord_grid_key(lat, lon)}:{start_str}:{end_str}"
    neg_key = f"{cache_key}:neg"
    ttl = float(settings.INSIGHTS_ARCHIVE_CACHE_TTL_SECONDS)
    now_mono = time.monotonic()

    if cache is not None and cache_key in cache:
        ts, payload = cache[cache_key]
        age = max(0.0, round(now_mono - ts, 2))
        if age < ttl:
            arch, fetched_at = payload
            return arch, fetched_at, True, age, "", None, "ok"

    # Short negative cache for rate-limited cells so callers fail fast instead of hammering upstream
    if cache is not None and neg_key in cache:
        exp_at, neg_payload = cache[neg_key]
        rem_s = exp_at - now_mono
        if rem_s > 0:
            _orig_retry, err_msg = neg_payload
            return (
                None,
                datetime.now(UTC).isoformat(),
                True,
                0.0,
                err_msg,
                max(1, int(math.ceil(rem_s))),
                "rate_limited",
            )
        cache.pop(neg_key, None)

    if storage is not None and hasattr(storage, "get_archive_cache"):
        hit = storage.get_archive_cache(cache_key, ttl)
        if hit is not None:
            payload_json, fetched_at, age = hit
            arch = OpenMeteoArchiveData.model_validate_json(payload_json)
            if cache is not None:
                cache[cache_key] = (now_mono - min(age, ttl - 1.0), (arch, fetched_at))
            return arch, fetched_at, True, age, "", None, "ok"

    # Single-flight deduplication: concurrent cold requests for the same rounded point share 1 call
    loop_key = (id(asyncio.get_running_loop()), cache_key)
    existing = _ARCHIVE_INFLIGHT.get(loop_key)
    if existing is not None and not existing.done():
        return await asyncio.shield(existing)  # type: ignore[return-value]

    task = asyncio.create_task(
        _fetch_archive_upstream(
            grid_lat=grid_lat,
            grid_lon=grid_lon,
            start_str=start_str,
            end_str=end_str,
            cache_key=cache_key,
            neg_key=neg_key,
            registry=registry,
            cache=cache,
            storage=storage,
        )
    )
    _ARCHIVE_INFLIGHT[loop_key] = task
    try:
        return await asyncio.shield(task)
    finally:
        if _ARCHIVE_INFLIGHT.get(loop_key) is task and task.done():
            _ARCHIVE_INFLIGHT.pop(loop_key, None)


async def _fetch_forecast_cached(
    lat: float,
    lon: float,
    *,
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None,
) -> tuple[OpenMeteoForecastData | None, str, bool, float, str]:
    cache_key = f"insights_soil_fc:{_coord_fc_key(lat, lon)}"
    ttl = float(settings.WEATHER_CACHE_TTL_SECONDS)
    now_mono = time.monotonic()

    if cache is not None and cache_key in cache:
        ts, payload = cache[cache_key]
        age = max(0.0, round(now_mono - ts, 2))
        if age < ttl:
            fc_data, fetched_at = payload
            return fc_data, fetched_at, True, age, ""

    try:
        res = await registry.open_meteo.forecast(lat, lon, forecast_days=7)
        fetched_at = res.fetched_at.isoformat()
        if cache is not None:
            cache[cache_key] = (now_mono, (res.data, fetched_at))
        return res.data, fetched_at, False, 0.0, ""
    except ProviderError as exc:
        return None, datetime.now(UTC).isoformat(), False, 0.0, exc.message


def _build_soil_layers(
    fc: OpenMeteoForecastData,
    layer_specs: list[tuple[str, str]],
    unit: str,
) -> list[SoilDepthMetric]:
    layers: list[SoilDepthMetric] = []
    hourly = fc.hourly or {}
    current_map = fc.current or {}
    for depth_cm, var_name in layer_specs:
        series_raw = hourly.get(var_name) or []
        vals: list[float] = []
        for item in series_raw:
            if item is None:
                continue
            try:
                vals.append(float(item))
            except (TypeError, ValueError):
                continue
        mean_7d = round(sum(vals) / len(vals), 3 if unit == "m3/m3" else 1) if vals else None

        cur_val_raw = current_map.get(var_name)
        if cur_val_raw is None and vals:
            cur_val_raw = vals[0]
        cur_val: float | None = None
        if cur_val_raw is not None:
            try:
                cur_val = round(float(cur_val_raw), 3 if unit == "m3/m3" else 1)
            except (TypeError, ValueError):
                cur_val = None

        layers.append(
            SoilDepthMetric(
                depth_cm=depth_cm,
                variable=var_name,
                current=cur_val,
                mean_7d=mean_7d,
                unit=unit,
            )
        )
    return layers


def _resolve_yield_block(
    *,
    crop_id: str,
    state: str,
    district: str,
    season: Season,
    rain_by_year: dict[int, float] | None,
) -> tuple[YieldInsightsBlock, dict[str, str]]:
    crop_doc = _load_yield_crop_file(crop_id)
    norm_state = normalize_state_name(state)
    norm_district = normalize_district_name(district)
    meta = {
        "source_url": "https://api.data.gov.in/resource/35be999b-0208-4354-b557-f6ca9a5355de",
        "licence": "GODL-India",
        "retrieved_at": "",
        "period": "1997-2015",
    }

    if not crop_doc:
        return (
            YieldInsightsBlock(
                status="empty",
                detail=f"No ingested official APY dataset found for crop '{crop_id}'.",
                scope="none",
                normalized_state=norm_state,
                normalized_district=norm_district,
            ),
            meta,
        )

    meta["source_url"] = str(crop_doc.get("source_url") or meta["source_url"])
    meta["licence"] = str(crop_doc.get("licence") or meta["licence"])
    meta["retrieved_at"] = str(crop_doc.get("retrieved_at") or "")

    records_by_state = crop_doc.get("records_by_state") or {}
    state_totals = crop_doc.get("state_totals") or {}

    def _pick_season(season_map: dict[str, list[dict[str, Any]]]) -> tuple[str, list[dict[str, Any]]]:
        if season.value in season_map and season_map[season.value]:
            return season.value, season_map[season.value]
        if "whole_year" in season_map and season_map["whole_year"]:
            return "whole_year", season_map["whole_year"]
        return "", []

    matched_scope: str = "none"
    matched_season = ""
    fallback_reason = ""
    raw_series: list[dict[str, Any]] = []

    state_dists = records_by_state.get(norm_state) or {}
    dist_seasons = state_dists.get(norm_district)
    if dist_seasons:
        matched_season, raw_series = _pick_season(dist_seasons)
        if raw_series:
            matched_scope = "district"

    if not raw_series:
        st_seasons = state_totals.get(norm_state)
        if st_seasons:
            matched_season, raw_series = _pick_season(st_seasons)
            if raw_series:
                matched_scope = "state"
                fallback_reason = (
                    f"No district APY series for {norm_district} ({crop_id}, {season.value}); "
                    f"showing {norm_state} state aggregate."
                )

    if not raw_series:
        return (
            YieldInsightsBlock(
                status="empty",
                detail=(
                    f"No official APY yield series available for {crop_id} in "
                    f"{norm_district}, {norm_state} ({season.value})."
                ),
                scope="none",
                normalized_state=norm_state,
                normalized_district=norm_district,
            ),
            meta,
        )

    series = [
        YieldYearPoint(
            year=int(item["year"]),
            area_ha=float(item["area_ha"]),
            production_tonnes=float(item["production_tonnes"]),
            yield_kg_ha=float(item["yield_kg_ha"]),
        )
        for item in raw_series
    ]
    years = [p.year for p in series]
    meta["period"] = f"{min(years)}-{max(years)}"
    stats = compute_yield_statistics(series, rain_by_year)
    return (
        YieldInsightsBlock(
            status="ok",
            detail=fallback_reason,
            scope=matched_scope,  # type: ignore[arg-type]
            normalized_state=norm_state,
            normalized_district=norm_district,
            matched_season=matched_season,
            fallback_reason=fallback_reason,
            series=series,
            **stats,
        ),
        meta,
    )


def _render_takeaway(key: str, locale: LangCode, params: dict[str, str | int | float]) -> str:
    reasons = _load_reasons()
    locales = reasons.get("locales", {})
    loc_block = locales.get(locale, {})
    templates = loc_block.get("insight_takeaways") or locales.get("en", {}).get("insight_takeaways", {})
    tmpl = templates.get(key) or locales.get("en", {}).get("insight_takeaways", {}).get(key, key)
    try:
        return str(tmpl).format(**params)
    except (KeyError, ValueError):
        return str(tmpl)


async def get_insights(
    req: InsightsRequest,
    *,
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None = None,
    storage: Any | None = None,
) -> InsightsResponse:
    """Compute independent historical climate, dry-spell, yield, price, and soil profile insights."""
    t_start = time.monotonic()
    crop_id = req.crop_id.strip().lower()
    crops = _load_crops_by_id()
    crop_obj = crops.get(crop_id)
    if crop_obj is None:
        raise HTTPException(status_code=422, detail=f"Unsupported crop_id: {req.crop_id}")

    crop_display = (
        (crop_obj.get("names") or {}).get(req.locale) if req.locale != "en" else crop_obj.get("name")
    ) or str(crop_obj.get("name") or crop_id)

    reasons = _load_reasons()
    loc_reasons = (reasons.get("locales") or {}).get(req.locale) or {}
    season_label = (loc_reasons.get("labels") or {}).get("season", {}).get(req.season.value, req.season.value)
    soil_label = (loc_reasons.get("labels") or {}).get("soil", {}).get(req.soil.value, req.soil.value)

    end_year = datetime.now(UTC).year - 1
    years_window = settings.INSIGHTS_ARCHIVE_YEARS
    start_year = end_year - years_window + 1
    if req.season == Season.RABI:
        start_year = end_year - years_window
    start_str = f"{start_year}-01-01"
    end_str = f"{end_year}-12-31"

    archive_task = _fetch_archive_cached(
        req.lat,
        req.lon,
        start_str=start_str,
        end_str=end_str,
        registry=registry,
        settings=settings,
        cache=cache,
        storage=storage,
    )
    forecast_task = _fetch_forecast_cached(
        req.lat,
        req.lon,
        registry=registry,
        settings=settings,
        cache=cache,
    )
    mandi_task = get_mandi_prices(
        state=req.state,
        district=req.district,
        commodity=crop_id,
        lat=req.lat,
        lon=req.lon,
        locale=req.locale,
        registry=registry,
        settings=settings,
        cache=cache,
    )

    archive_t = asyncio.create_task(archive_task)
    forecast_t = asyncio.create_task(forecast_task)
    mandi_t = asyncio.create_task(mandi_task)
    _done, pending = await asyncio.wait(
        {archive_t, forecast_t, mandi_t},
        timeout=INSIGHTS_BLOCK_DEADLINE_SECONDS,
    )
    for p_task in pending:
        p_task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)

    def _task_val(t: asyncio.Task[Any]) -> Any:
        if t.cancelled():
            return TimeoutError(f"Insights block timed out after {INSIGHTS_BLOCK_DEADLINE_SECONDS:.0f}s.")
        exc = t.exception()
        return exc if exc is not None else t.result()

    archive_res = _task_val(archive_t)
    forecast_res = _task_val(forecast_t)
    mandi_res = _task_val(mandi_t)

    now_iso = datetime.now(UTC).isoformat()

    # 1. Rain history & 2. Dry spells
    rain_need_raw = crop_obj.get("rainfall_need_mm")
    crop_need = (
        CropRainfallNeed(
            min_mm=float(rain_need_raw["min_mm"]),
            max_mm=float(rain_need_raw["max_mm"]),
            verification=str(rain_need_raw.get("verification", "TODO-VERIFY")),
            source=str(rain_need_raw.get("source", "")),
        )
        if isinstance(rain_need_raw, dict)
        else None
    )
    dry_tol_raw = crop_obj.get("dry_spell_tolerance_days") or {}
    dry_tol_days = int(dry_tol_raw["max_days"]) if "max_days" in dry_tol_raw else None

    archive_data: OpenMeteoArchiveData | None = None
    archive_fetched_at = now_iso
    archive_cached = False
    archive_age = 0.0
    archive_err = ""
    archive_retry_after: int | None = None
    archive_status = "unavailable"
    if isinstance(archive_res, Exception):
        archive_err = str(archive_res)
    else:
        (
            archive_data,
            archive_fetched_at,
            archive_cached,
            archive_age,
            archive_err,
            archive_retry_after,
            archive_status,
        ) = archive_res

    rain_by_year: dict[int, float] | None = None
    if archive_data is None:
        fail_status = "rate_limited" if archive_status == "rate_limited" else "unavailable"
        detail_msg = (
            f"Rate limited — try again in {archive_retry_after} seconds."
            if fail_status == "rate_limited" and archive_retry_after
            else (archive_err or "Historical rainfall archive unavailable.")
        )
        rain_block = RainHistoryBlock(
            status=fail_status,
            detail=detail_msg,
            season=req.season,
            season_months=sorted(SEASON_MONTHS[req.season]),
            crop_need_mm=crop_need,
            retry_after_seconds=archive_retry_after,
        )
        dry_block = DrySpellsBlock(
            status=fail_status,
            detail=detail_msg,
            threshold_mm=settings.INSIGHTS_DRY_SPELL_THRESHOLD_MM,
            tolerance_days=dry_tol_days,
            tolerance_verification=str(dry_tol_raw.get("verification", "TODO-VERIFY")),
            tolerance_source=str(dry_tol_raw.get("source", "")),
            retry_after_seconds=archive_retry_after,
        )
    else:
        rain_pts, dry_pts = compute_seasonal_rain_and_dry_spells(
            archive_data,
            season=req.season,
            start_year=start_year,
            end_year=end_year,
            dry_threshold_mm=settings.INSIGHTS_DRY_SPELL_THRESHOLD_MM,
            rain_min_mm=crop_need.min_mm if crop_need else None,
            rain_max_mm=crop_need.max_mm if crop_need else None,
            dry_tolerance_days=dry_tol_days,
        )
        monthly_pts = compute_monthly_rainfall(
            archive_data,
            start_year=start_year,
            end_year=end_year,
        )
        rain_by_year = {p.year: p.total_mm for p in rain_pts}
        totals_sorted = sorted(p.total_mm for p in rain_pts)
        adequate_c = sum(1 for p in rain_pts if p.adequacy == "adequate")
        short_c = sum(1 for p in rain_pts if p.adequacy == "short")
        excess_c = sum(1 for p in rain_pts if p.adequacy == "excess")
        rain_block = RainHistoryBlock(
            status="ok" if rain_pts else "empty",
            archive_lat=archive_data.latitude,
            archive_lon=archive_data.longitude,
            season=req.season,
            season_months=sorted(SEASON_MONTHS[req.season]),
            year_range=f"{rain_pts[0].year}-{rain_pts[-1].year}" if rain_pts else "",
            years_total=len(rain_pts),
            mean_mm=round(sum(totals_sorted) / len(totals_sorted), 1) if totals_sorted else None,
            percentiles_mm={
                "p10": compute_percentile(totals_sorted, 0.10),
                "p25": compute_percentile(totals_sorted, 0.25),
                "p50": compute_percentile(totals_sorted, 0.50),
                "p75": compute_percentile(totals_sorted, 0.75),
                "p90": compute_percentile(totals_sorted, 0.90),
            }
            if totals_sorted
            else {},
            crop_need_mm=crop_need,
            adequacy=RainAdequacyCounts(
                adequate_seasons=adequate_c,
                short_seasons=short_c,
                excess_seasons=excess_c,
                total_seasons=len(rain_pts),
            ),
            seasons=rain_pts,
            monthly=monthly_pts,
            cached=archive_cached,
            cache_age_seconds=archive_age,
        )

        dry_sorted = sorted(float(p.max_consecutive_dry_days) for p in dry_pts)
        exceeded_c = sum(1 for p in dry_pts if p.exceeded_tolerance)
        dry_block = DrySpellsBlock(
            status="ok" if dry_pts else "empty",
            threshold_mm=settings.INSIGHTS_DRY_SPELL_THRESHOLD_MM,
            tolerance_days=dry_tol_days,
            tolerance_verification=str(dry_tol_raw.get("verification", "TODO-VERIFY")),
            tolerance_source=str(dry_tol_raw.get("source", "")),
            exceeded_seasons=exceeded_c,
            total_seasons=len(dry_pts),
            distribution_days={
                "min": dry_sorted[0],
                "p25": compute_percentile(dry_sorted, 0.25),
                "p50": compute_percentile(dry_sorted, 0.50),
                "p75": compute_percentile(dry_sorted, 0.75),
                "p90": compute_percentile(dry_sorted, 0.90),
                "max": dry_sorted[-1],
                "mean": round(sum(dry_sorted) / len(dry_sorted), 1),
            }
            if dry_sorted
            else {},
            seasons=dry_pts,
        )

    # 3. Yield block
    yield_block, yield_meta = _resolve_yield_block(
        crop_id=crop_id,
        state=req.state,
        district=req.district,
        season=req.season,
        rain_by_year=rain_by_year,
    )

    # 4. Price block (MSP history + latest mandi snapshot)
    msp_doc = _load_msp_history()
    msp_crop = (msp_doc.get("crops") or {}).get(crop_id) or {}
    msp_points = [
        MspHistoryPoint(
            year=str(pt["year"]),
            price=float(pt["price"]),
            grade=str(pt.get("grade", "")),
            price_type=str(msp_crop.get("price_type", "MSP")),
            unit=str(msp_crop.get("unit", "INR/quintal")),
        )
        for pt in msp_crop.get("series", [])
    ]
    if isinstance(mandi_res, Exception):
        latest_mandi = LatestMandiSnapshot(
            status="unavailable",
            detail=str(mandi_res),
            fetched_at=now_iso,
        )
    elif mandi_res.status == "ok" and mandi_res.records:
        top_rec = mandi_res.records[0]
        latest_mandi = LatestMandiSnapshot(
            status="ok",
            market=top_rec.market,
            district=top_rec.district,
            commodity=top_rec.commodity,
            arrival_date=top_rec.arrival_date,
            modal_price=top_rec.modal_price,
            min_price=top_rec.min_price,
            max_price=top_rec.max_price,
            source=mandi_res.source,
            fetched_at=mandi_res.fetched_at,
        )
    else:
        latest_mandi = LatestMandiSnapshot(
            status="empty" if mandi_res.status == "empty" else "unavailable",
            source=mandi_res.source,
            fetched_at=mandi_res.fetched_at,
            detail=mandi_res.detail,
        )

    price_status = "ok"
    if not msp_points and latest_mandi.status == "unavailable":
        price_status = "unavailable"
    elif latest_mandi.status == "unavailable":
        price_status = "partial"

    price_block = PriceInsightsBlock(
        status=price_status,  # type: ignore[arg-type]
        forecast_supported=False,
        msp_verification=str(msp_crop.get("verification", "TODO-VERIFY")),
        msp_source_url=str(msp_crop.get("source_url", "https://pib.gov.in/")),
        msp_history=msp_points,
        latest_mandi=latest_mandi,
    )

    # 5. Soil profile block (live Open-Meteo 5-depth moisture + 4-depth temp + typical horizons + root depth)
    profiles_doc = _load_soil_profiles()
    soil_spec = (profiles_doc.get("profiles") or {}).get(req.soil.value) or {}
    horizons = [SoilHorizonItem(**h) for h in soil_spec.get("horizons", [])]
    root_raw = crop_obj.get("root_depth_cm")
    crop_root = (
        CropRootDepth(
            min=float(root_raw["min"]),
            max=float(root_raw["max"]),
            typical=float(root_raw["typical"]),
            verification=str(root_raw.get("verification", "TODO-VERIFY")),
            source=str(root_raw.get("source", "")),
        )
        if isinstance(root_raw, dict)
        else None
    )

    fc_data: OpenMeteoForecastData | None = None
    fc_fetched_at = now_iso
    fc_cached = False
    fc_err = ""
    if isinstance(forecast_res, Exception):
        fc_err = str(forecast_res)
    else:
        fc_data, fc_fetched_at, fc_cached, _fc_age, fc_err = forecast_res

    moisture_layers: list[SoilDepthMetric] = []
    temp_layers: list[SoilDepthMetric] = []
    if fc_data is not None:
        moisture_layers = _build_soil_layers(fc_data, SOIL_MOISTURE_LAYERS, "m3/m3")
        temp_layers = _build_soil_layers(fc_data, SOIL_TEMPERATURE_LAYERS, "°C")

    soil_status: str = (
        "ok" if (fc_data is not None and horizons) else ("partial" if horizons or fc_data else "unavailable")
    )
    soil_test_summary = req.soil_test.model_dump(exclude_none=True) if req.soil_test is not None else None
    sg_est = estimate_soil(req.lat, req.lon)
    sg_depths: list[SoilGridDepthEstimate] = []
    if sg_est.status == "ok" and sg_est.depths:
        for d_item in sg_est.depths:
            props_copy = {k: v.model_copy() for k, v in d_item.properties.items()}
            # When a farmer supplied measured topsoil lab values, replace topsoil estimates (0-5 & 5-15 cm)
            if req.soil_test is not None and d_item.depth_cm in ("0-5cm", "5-15cm"):
                if req.soil_test.ph is not None:
                    props_copy["phh2o"] = SoilGridQuantileValue(
                        mean=round(float(req.soil_test.ph), 2),
                        q05=None,
                        q95=None,
                        unit="pH",
                        measured=True,
                    )
                if req.soil_test.oc is not None:
                    # Organic carbon (%) * 10 = g/kg to match SoilGrids SOC unit
                    props_copy["soc"] = SoilGridQuantileValue(
                        mean=round(float(req.soil_test.oc) * 10.0, 2),
                        q05=None,
                        q95=None,
                        unit="g/kg",
                        measured=True,
                    )
            sg_depths.append(SoilGridDepthEstimate(depth_cm=d_item.depth_cm, properties=props_copy))

    soil_profile_block = SoilProfileBlock(
        status=soil_status,  # type: ignore[arg-type]
        detail=fc_err,
        soil_type=req.soil,
        typical_label="typical",
        profile_verification=str(soil_spec.get("verification", "TODO-VERIFY")),
        profile_source=str(soil_spec.get("source", "https://nbsslup.icar.gov.in/")),
        order_label=str(soil_spec.get("order_label", "")),
        drainage=str(soil_spec.get("drainage", "")),
        horizons=horizons,
        crop_root_depth_cm=crop_root,
        moisture_layers=moisture_layers,
        temperature_layers=temp_layers,
        soil_test_summary=soil_test_summary,
        soilgrids_depths=sg_depths,
        soilgrids_notice="Estimated from a global map, not a lab test" if sg_depths else "",
    )

    # 6. Deterministic takeaways[]
    takeaways: list[InsightTakeaway] = []
    if rain_block.status == "ok" and rain_block.mean_mm is not None and crop_need is not None:
        p_rain = {
            "adequate": rain_block.adequacy.adequate_seasons,
            "total": rain_block.adequacy.total_seasons,
            "season": season_label,
            "mean_mm": rain_block.mean_mm,
            "min_mm": int(crop_need.min_mm),
            "max_mm": int(crop_need.max_mm),
        }
        sev = (
            "positive"
            if rain_block.adequacy.adequate_seasons >= max(1, rain_block.adequacy.total_seasons // 2)
            else "warning"
        )
        takeaways.append(
            InsightTakeaway(
                key="rain_adequacy",
                params=p_rain,
                severity=sev,  # type: ignore[arg-type]
                text=_render_takeaway("rain_adequacy", req.locale, p_rain),
            )
        )

    if dry_block.status == "ok" and dry_block.tolerance_days is not None and dry_block.distribution_days:
        p_dry = {
            "exceeded": dry_block.exceeded_seasons,
            "total": dry_block.total_seasons,
            "tolerance": dry_block.tolerance_days,
            "p50_days": dry_block.distribution_days.get("p50", 0),
        }
        sev_d = "caution" if dry_block.exceeded_seasons > dry_block.total_seasons * 0.4 else "info"
        takeaways.append(
            InsightTakeaway(
                key="dry_spell_risk",
                params=p_dry,
                severity=sev_d,  # type: ignore[arg-type]
                text=_render_takeaway("dry_spell_risk", req.locale, p_dry),
            )
        )

    if yield_block.status == "ok" and yield_block.moving_avg_5y_kg_ha is not None:
        scope_label = (
            yield_block.normalized_district
            if yield_block.scope == "district"
            else yield_block.normalized_state
        )
        trend = yield_block.linear_trend_pct_per_year or 0.0
        y_key = (
            "yield_trend_up"
            if trend >= 0.5
            else ("yield_trend_down" if trend <= -0.5 else "yield_trend_flat")
        )
        p_y = {
            "scope_label": scope_label.title(),
            "crop": crop_display,
            "avg_5y": yield_block.moving_avg_5y_kg_ha,
            "trend": abs(trend) if y_key == "yield_trend_up" else trend,
            "n": yield_block.n_years,
        }
        takeaways.append(
            InsightTakeaway(
                key=y_key,
                params=p_y,
                severity="positive"
                if y_key == "yield_trend_up"
                else ("warning" if y_key == "yield_trend_down" else "info"),
                text=_render_takeaway(y_key, req.locale, p_y),
            )
        )
        if yield_block.spearman_vs_rain and yield_block.spearman_vs_rain.rho is not None:
            p_corr = {"n": yield_block.spearman_vs_rain.n, "rho": yield_block.spearman_vs_rain.rho}
            takeaways.append(
                InsightTakeaway(
                    key="yield_rain_corr",
                    params=p_corr,
                    severity="info",
                    text=_render_takeaway("yield_rain_corr", req.locale, p_corr),
                )
            )
    else:
        p_yu = {"crop": crop_display, "district": req.district, "state": req.state}
        takeaways.append(
            InsightTakeaway(
                key="yield_unavailable",
                params=p_yu,
                severity="info",
                text=_render_takeaway("yield_unavailable", req.locale, p_yu),
            )
        )

    if moisture_layers and crop_root:
        top_vals = [m.current for m in moisture_layers[:3] if m.current is not None]
        if top_vals:
            surf_avg = round(sum(top_vals) / len(top_vals), 3)
            p_sm = {
                "surface_m3": surf_avg,
                "soil": soil_label,
                "root_cm": int(crop_root.typical),
                "crop": crop_display,
            }
            takeaways.append(
                InsightTakeaway(
                    key="soil_moisture_root",
                    params=p_sm,
                    severity="info",
                    text=_render_takeaway("soil_moisture_root", req.locale, p_sm),
                )
            )

    if msp_points:
        latest_msp = msp_points[-1]
        if latest_mandi.status == "ok" and latest_mandi.modal_price is not None:
            p_pr = {
                "price_type": latest_msp.price_type,
                "latest_msp": int(latest_msp.price),
                "latest_year": latest_msp.year,
                "mandi_modal": int(latest_mandi.modal_price),
                "mandi_date": latest_mandi.arrival_date,
            }
            takeaways.append(
                InsightTakeaway(
                    key="price_msp_latest",
                    params=p_pr,
                    severity="info",
                    text=_render_takeaway("price_msp_latest", req.locale, p_pr),
                )
            )
        else:
            p_pr2 = {
                "price_type": latest_msp.price_type,
                "latest_msp": int(latest_msp.price),
                "latest_year": latest_msp.year,
            }
            takeaways.append(
                InsightTakeaway(
                    key="price_msp_only",
                    params=p_pr2,
                    severity="info",
                    text=_render_takeaway("price_msp_only", req.locale, p_pr2),
                )
            )

    # 7. User-friendly provenance[] (no internal filenames exposed)
    provenance: list[InsightProvenance] = [
        InsightProvenance(
            id="open_meteo_archive",
            label_key="provenance_open_meteo_archive",
            url="https://open-meteo.com/en/docs/historical-weather-api",
            period=rain_block.year_range or f"{start_year}-{end_year}",
            fetched_at=archive_fetched_at,
            licence="CC BY 4.0 (Non-commercial free tier)",
            status="cached" if archive_cached else ("live" if archive_data is not None else "static"),
        ),
        InsightProvenance(
            id="open_meteo_soil_forecast",
            label_key="provenance_open_meteo_soil_forecast",
            url="https://open-meteo.com/en/docs",
            period="Current + 7-day forecast",
            fetched_at=fc_fetched_at,
            licence="CC BY 4.0 (Non-commercial free tier)",
            status="cached" if fc_cached else ("live" if fc_data is not None else "static"),
        ),
        InsightProvenance(
            id="datagovin_apy",
            label_key="provenance_datagovin_apy",
            url=yield_meta["source_url"],
            period=yield_meta["period"],
            fetched_at=yield_meta["retrieved_at"] or now_iso,
            licence=yield_meta["licence"],
            status="static",
        ),
        InsightProvenance(
            id="msp_history",
            label_key="provenance_msp_history",
            url=price_block.msp_source_url or "https://pib.gov.in/",
            period=f"{msp_points[0].year}..{msp_points[-1].year}" if msp_points else "2020-21..2026-27",
            fetched_at=now_iso,
            licence="Public Government Notification (GoI)",
            status="expert_review_pending",
        ),
        InsightProvenance(
            id="agmarknet_mandi",
            label_key="provenance_datagovin_agmarknet",
            url="https://data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070",
            period=latest_mandi.arrival_date or "Latest arrival snapshot",
            fetched_at=latest_mandi.fetched_at or now_iso,
            licence="GODL-India",
            status="cached" if (not isinstance(mandi_res, Exception) and mandi_res.cached) else "live",
        ),
        InsightProvenance(
            id="soil_horizons_typical",
            label_key="provenance_icar_nbsslup_soil_profiles",
            url=soil_profile_block.profile_source or "https://nbsslup.icar.gov.in/",
            period="Benchmark typical horizons",
            fetched_at=now_iso,
            licence="ICAR Reference (TODO-VERIFY)",
            status="expert_review_pending",
        ),
        InsightProvenance(
            id="crop_agronomy_thresholds",
            label_key="provenance_crop_agronomy_rules",
            url="https://icar.org.in/",
            period=str(crops[crop_id].get("verification", "TODO-VERIFY")),
            fetched_at=now_iso,
            licence="TODO-VERIFY pending agronomist sign-off",
            status="expert_review_pending",
        ),
        *(
            [
                InsightProvenance(
                    id="isric_soilgrids",
                    label_key="provenance_isric_soilgrids",
                    url="https://docs.isric.org/globaldata/soilgrids/",
                    period="6 standard depths (0-200 cm)",
                    fetched_at=sg_est.fetched_at or now_iso,
                    licence="CC BY 4.0 (Poggio et al., 2021)",
                    status="static",
                )
            ]
            if sg_depths
            else []
        ),
    ]

    # 8. Season-risk ML block (strict version pinning, abstention, display-only unless gated)
    sr_ref_year, sr_weather = extract_latest_seasonal_weather(
        archive_data.daily if archive_data is not None else None,
        req.season,
    )
    sr_soil = extract_soil_features_for_point(req.lat, req.lon)
    sr_svc = get_season_risk_service()
    season_risk_block = sr_svc.predict(
        crop_id=crop_id,
        state=req.state,
        season=req.season,
        weather_features=sr_weather,
        soil_features=sr_soil,
        reference_year=sr_ref_year,
    )
    if season_risk_block.status == "ok":
        sr_meta = sr_svc.meta or {}
        provenance.append(
            InsightProvenance(
                id="season_risk_model",
                label_key="provenance_season_risk_model",
                url="https://data.gov.in/resource/35be999b-0208-4354-b557-f6ca9a5355de",
                period=(
                    f"{sr_meta.get('year_min', 1997)}-{sr_meta.get('year_max', 2014)}"
                    f" (v{sr_meta.get('model_version', '1.0.0')})"
                ),
                fetched_at=str(sr_meta.get("trained_at") or now_iso),
                licence="GODL-India + CC BY 4.0 + ODbL 1.0",
                status="static",
            )
        )

    # 9. Historical gross income band ("what past seasons paid", constant rupees, costs omitted honestly)
    income_history_block = compute_income_history(
        crop_id=crop_id,
        state=req.state,
        season=req.season,
        yield_series=yield_block.series,
        yield_scope=yield_block.scope,
    )
    if income_history_block.status == "ok":
        provenance.append(
            InsightProvenance(
                id="income_history_msp_wpi",
                label_key="provenance_msp_historical_income",
                url=income_history_block.source_url or "https://rbi.org.in/",
                period=income_history_block.year_range or "2005-06..2014-15",
                fetched_at=now_iso,
                licence="GODL-India + RBI/OEA Public Data (TODO-VERIFY)",
                status="expert_review_pending",
            )
        )

    latency_ms = round((time.monotonic() - t_start) * 1000.0, 2)
    return InsightsResponse(
        crop_id=crop_id,
        crop_name=crop_display,
        state=req.state,
        district=req.district,
        season=req.season,
        soil=req.soil,
        locale=req.locale,
        rain_history=rain_block,
        dry_spells=dry_block,
        yield_data=yield_block,
        price=price_block,
        soil_profile=soil_profile_block,
        season_risk=season_risk_block,
        income_history=income_history_block,
        takeaways=takeaways,
        provenance=provenance,
        latency_ms=latency_ms,
        fetched_at=now_iso,
    )
