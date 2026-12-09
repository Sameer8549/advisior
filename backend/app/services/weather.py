"""Weather forecast, 7-year historical outlook, and deterministic day-advisory rules."""

from __future__ import annotations

import json
import time
from datetime import UTC, date, datetime
from functools import lru_cache
from typing import Any

from fastapi import HTTPException

from app.config import DATA_DIR, Settings
from app.providers.openmeteo import OpenMeteoArchiveData, OpenMeteoForecastData
from app.providers.registry import ProviderError, ProviderRegistry
from app.schemas import (
    ActivityAdvice,
    AdvisorDay,
    AdvisorDaysResponse,
    DailyWeatherSummary,
    DayAdviceStatus,
    DayAlert,
    HourlyWeatherPoint,
    LangCode,
    OutlookResponse,
    RainLevel,
    Season,
    WeatherResponse,
)

DAY_ADVICE_PATH = DATA_DIR / "day_advice.json"
CROPS_JSON_PATH = DATA_DIR / "crops.json"

SEASON_MONTHS: dict[Season, set[int]] = {
    Season.KHARIF: {6, 7, 8, 9, 10},
    Season.RABI: {11, 12, 1, 2, 3},
    Season.ZAID: {3, 4, 5, 6},
}

THRESHOLDS_SOURCE = (
    "TODO-VERIFY: Conservative IMD / ICAR agro-met operational thresholds pending agronomist sign-off"
)


@lru_cache(maxsize=1)
def _load_day_advice_messages() -> dict[str, dict[str, str]]:
    if not DAY_ADVICE_PATH.is_file():
        return {}
    payload = json.loads(DAY_ADVICE_PATH.read_text(encoding="utf-8"))
    return dict(payload.get("messages", {}))


@lru_cache(maxsize=1)
def _load_crop_ids() -> dict[str, dict[str, Any]]:
    if not CROPS_JSON_PATH.is_file():
        return {}
    data = json.loads(CROPS_JSON_PATH.read_text(encoding="utf-8"))
    return {str(c["id"]).lower(): c for c in data.get("crops", []) if "id" in c}


def render_day_message(key: str, locale: LangCode, **kwargs: Any) -> str:
    """Render localized day-advisory reason from day_advice.json with safe English fallback."""
    msgs = _load_day_advice_messages()
    entry = msgs.get(key, {})
    template = entry.get(locale) or entry.get("en") or key
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError):
        return template


def _coord_key(lat: float, lon: float) -> str:
    return f"{round(lat, 2):.2f},{round(lon, 2):.2f}"


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _parse_forecast(
    data: OpenMeteoForecastData,
) -> tuple[list[DailyWeatherSummary], list[HourlyWeatherPoint]]:
    hourly_raw = data.hourly or {}
    h_times = hourly_raw.get("time") or []
    h_precip = hourly_raw.get("precipitation") or []
    h_temp = hourly_raw.get("temperature_2m") or []
    h_wind = hourly_raw.get("wind_speed_10m") or []
    h_sm0 = hourly_raw.get("soil_moisture_0_to_1cm") or []
    h_sm1 = hourly_raw.get("soil_moisture_1_to_3cm") or []
    h_et0 = hourly_raw.get("et0_fao_evapotranspiration") or []

    hourly: list[HourlyWeatherPoint] = []
    sm_by_date: dict[str, list[float]] = {}
    for idx, t_str in enumerate(h_times):
        sm0 = _safe_float(h_sm0[idx] if idx < len(h_sm0) else None)
        sm1 = _safe_float(h_sm1[idx] if idx < len(h_sm1) else None)
        point = HourlyWeatherPoint(
            time=str(t_str),
            precipitation_mm=_safe_float(h_precip[idx] if idx < len(h_precip) else None),
            temperature_c=_safe_float(h_temp[idx] if idx < len(h_temp) else None),
            wind_speed_kmh=_safe_float(h_wind[idx] if idx < len(h_wind) else None),
            soil_moisture_0_1cm=sm0,
            soil_moisture_1_3cm=sm1,
            et0_mm=_safe_float(h_et0[idx] if idx < len(h_et0) else None),
        )
        hourly.append(point)
        day_part = str(t_str)[:10]
        if sm0 is not None:
            sm_by_date.setdefault(day_part, []).append(sm0)

    daily_raw = data.daily or {}
    d_dates = daily_raw.get("time") or []
    d_tmax = daily_raw.get("temperature_2m_max") or []
    d_tmin = daily_raw.get("temperature_2m_min") or []
    d_psum = daily_raw.get("precipitation_sum") or []
    d_pprob = daily_raw.get("precipitation_probability_max") or []
    d_wmax = daily_raw.get("wind_speed_10m_max") or []
    d_et0 = daily_raw.get("et0_fao_evapotranspiration_sum") or []

    daily: list[DailyWeatherSummary] = []
    for idx, d_str in enumerate(d_dates):
        d_key = str(d_str)
        sm_vals = sm_by_date.get(d_key, [])
        sm_mean = round(sum(sm_vals) / len(sm_vals), 3) if sm_vals else None
        daily.append(
            DailyWeatherSummary(
                date=d_key,
                temp_max_c=_safe_float(d_tmax[idx] if idx < len(d_tmax) else None),
                temp_min_c=_safe_float(d_tmin[idx] if idx < len(d_tmin) else None),
                precipitation_sum_mm=_safe_float(d_psum[idx] if idx < len(d_psum) else None),
                precipitation_prob_pct=_safe_float(d_pprob[idx] if idx < len(d_pprob) else None),
                wind_speed_max_kmh=_safe_float(d_wmax[idx] if idx < len(d_wmax) else None),
                et0_sum_mm=_safe_float(d_et0[idx] if idx < len(d_et0) else None),
                soil_moisture_mean=sm_mean,
            )
        )
    return daily, hourly


async def get_weather(
    lat: float,
    lon: float,
    *,
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> WeatherResponse:
    """Return 7-day Open-Meteo weather forecast cached 15 minutes by rounded coordinates."""
    cache_key = f"weather:{_coord_key(lat, lon)}"
    ttl = float(settings.WEATHER_CACHE_TTL_SECONDS)
    now = time.monotonic()

    if cache is not None and cache_key in cache:
        ts, cached_entry = cache[cache_key]
        age = max(0.0, round(now - ts, 2))
        if age < ttl:
            return cached_entry.model_copy(update={"cached": True, "cache_age_seconds": age})

    try:
        res = await registry.open_meteo.forecast(lat, lon, forecast_days=7)
    except ProviderError as exc:
        return WeatherResponse(
            status="unavailable",
            latitude=lat,
            longitude=lon,
            fetched_at=datetime.now(UTC).isoformat(),
            cached=False,
            cache_age_seconds=0.0,
            detail=exc.message,
        )

    daily, hourly = _parse_forecast(res.data)
    response = WeatherResponse(
        status="ok",
        latitude=res.data.latitude,
        longitude=res.data.longitude,
        timezone=res.data.timezone,
        daily=daily,
        hourly=hourly,
        fetched_at=res.fetched_at.isoformat(),
        cached=False,
        cache_age_seconds=0.0,
    )
    if cache is not None:
        cache[cache_key] = (now, response)
    return response


def compute_seasonal_outlook(
    archive: OpenMeteoArchiveData,
    *,
    season: Season,
    start_year: int,
    end_year: int,
    settings: Settings,
) -> tuple[float, int, RainLevel]:
    """Compute multi-year mean seasonal rainfall (mm) and map to low/medium/high."""
    times = archive.daily.get("time") or []
    precips = archive.daily.get("precipitation_sum") or []
    target_months = SEASON_MONTHS[season]
    yearly_totals: dict[int, float] = {}

    for idx, dt_str in enumerate(times):
        p_val = _safe_float(precips[idx] if idx < len(precips) else None)
        if p_val is None:
            continue
        try:
            parsed = date.fromisoformat(str(dt_str)[:10])
        except ValueError:
            continue
        if parsed.month not in target_months:
            continue
        if season == Season.RABI:
            cycle_year = parsed.year if parsed.month >= 11 else parsed.year - 1
            if cycle_year < start_year or cycle_year >= end_year:
                continue
            bucket = cycle_year
        else:
            if parsed.year < start_year or parsed.year > end_year:
                continue
            bucket = parsed.year
        yearly_totals[bucket] = yearly_totals.get(bucket, 0.0) + max(0.0, p_val)

    years_sampled = len(yearly_totals)
    mean_mm = round(sum(yearly_totals.values()) / years_sampled, 1) if years_sampled else 0.0
    if mean_mm < settings.OUTLOOK_RAIN_LOW_MAX_MM:
        rain_level = RainLevel.LOW
    elif mean_mm <= settings.OUTLOOK_RAIN_HIGH_MIN_MM:
        rain_level = RainLevel.MEDIUM
    else:
        rain_level = RainLevel.HIGH
    return mean_mm, years_sampled, rain_level


async def get_outlook(
    lat: float,
    lon: float,
    season: Season,
    *,
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> OutlookResponse:
    """Fetch 7-year historical archive outlook cached 24h by rounded coordinates."""
    end_year = datetime.now(UTC).year - 1
    start_year = end_year - settings.OUTLOOK_ARCHIVE_YEARS + 1
    start_str = f"{start_year}-01-01"
    end_str = f"{end_year}-12-31"

    cache_key = f"archive:{_coord_key(lat, lon)}:{start_str}:{end_str}"
    ttl = float(settings.OUTLOOK_CACHE_TTL_SECONDS)
    now = time.monotonic()

    archive_data: OpenMeteoArchiveData | None = None
    fetched_at = datetime.now(UTC).isoformat()
    cached = False
    cache_age = 0.0

    if cache is not None and cache_key in cache:
        ts, payload = cache[cache_key]
        age = max(0.0, round(now - ts, 2))
        if age < ttl:
            archive_data, fetched_at = payload
            cached = True
            cache_age = age

    if archive_data is None:
        try:
            res = await registry.open_meteo.archive_daily(
                lat,
                lon,
                start_date=start_str,
                end_date=end_str,
            )
            archive_data = res.data
            fetched_at = res.fetched_at.isoformat()
            if cache is not None:
                cache[cache_key] = (now, (archive_data, fetched_at))
        except ProviderError as exc:
            return OutlookResponse(
                status="unavailable",
                latitude=lat,
                longitude=lon,
                season=season,
                fetched_at=datetime.now(UTC).isoformat(),
                detail=exc.message,
            )

    mean_mm, years_sampled, rain_level = compute_seasonal_outlook(
        archive_data,
        season=season,
        start_year=start_year,
        end_year=end_year,
        settings=settings,
    )
    return OutlookResponse(
        status="ok",
        latitude=archive_data.latitude,
        longitude=archive_data.longitude,
        season=season,
        rain_level=rain_level,
        mean_precipitation_mm=mean_mm,
        years_sampled=years_sampled,
        year_range=f"{start_year}-{end_year}",
        thresholds_mm={
            "low_max": settings.OUTLOOK_RAIN_LOW_MAX_MM,
            "high_min": settings.OUTLOOK_RAIN_HIGH_MIN_MM,
        },
        fetched_at=fetched_at,
        cached=cached,
        cache_age_seconds=cache_age,
    )


def _lookahead_rain_metrics(
    day_str: str,
    hourly: list[HourlyWeatherPoint],
) -> tuple[int | None, float]:
    """Return (hours_until_rain_in_next_24h, total_precip_next_24h) starting at 06:00 on day."""
    start_idx: int | None = None
    prefix = f"{day_str}T06:"
    for idx, pt in enumerate(hourly):
        if pt.time.startswith(prefix):
            start_idx = idx
            break
    if start_idx is None:
        for idx, pt in enumerate(hourly):
            if pt.time.startswith(day_str):
                start_idx = idx
                break
    if start_idx is None:
        return None, 0.0

    window = hourly[start_idx : start_idx + 24]
    hours_to_rain: int | None = None
    total_24h = 0.0
    for offset, pt in enumerate(window):
        p = pt.precipitation_mm or 0.0
        total_24h += p
        if hours_to_rain is None and p >= 1.0:
            hours_to_rain = max(1, offset)
    return hours_to_rain, round(total_24h, 1)


def evaluate_day_rules(
    day: DailyWeatherSummary,
    *,
    hourly: list[HourlyWeatherPoint],
    locale: LangCode,
    settings: Settings,
    crop_water_need: str | None = None,
) -> AdvisorDay:
    """Evaluate deterministic sowing/irrigation/spraying/harvest rules and alerts for one day."""
    rain_day = day.precipitation_sum_mm or 0.0
    temp_max = day.temp_max_c
    wind_max = day.wind_speed_max_kmh or 0.0
    sm = day.soil_moisture_mean
    et0 = day.et0_sum_mm or 0.0

    hours_to_rain, next_24h_rain = _lookahead_rain_metrics(day.date, hourly)
    effective_rain = max(rain_day, next_24h_rain)

    activities: list[ActivityAdvice] = []

    # 1. Sowing rule
    sow_status: DayAdviceStatus
    sow_key: str
    sow_kwargs: dict[str, Any] = {}
    if effective_rain >= settings.DAY_HEAVY_RAIN_24H_MM or (
        sm is not None and sm >= settings.DAY_WET_SOIL_MOISTURE and rain_day >= 10.0
    ):
        sow_status = "avoid"
        sow_key = "sow_avoid_heavy_rain"
        sow_kwargs = {"rain_mm": round(effective_rain, 1), "hours": hours_to_rain or 24}
    elif rain_day >= settings.DAY_SOW_RAIN_MAX_24H_MM or (
        sm is not None and sm >= settings.DAY_WET_SOIL_MOISTURE
    ):
        sow_status = "wait"
        sow_key = "sow_wait_wet"
        sow_kwargs = {"rain_mm": round(rain_day, 1)}
    elif sm is not None and sm <= settings.DAY_DRY_SOIL_MOISTURE and effective_rain < 5.0:
        sow_status = "wait"
        sow_key = "sow_wait_dry"
        sow_kwargs = {"moisture": round(sm, 3)}
    else:
        sow_status = "good"
        sow_key = "sow_good"
    activities.append(
        ActivityAdvice(
            action="sowing",
            status=sow_status,
            reason_key=sow_key,
            reason=render_day_message(sow_key, locale, **sow_kwargs),
        )
    )

    # 2. Irrigation rule (incorporating ET0 and soil moisture; stricter for low water-need crops)
    irr_status: DayAdviceStatus
    irr_key: str
    irr_kwargs: dict[str, Any] = {}
    wait_rain_thresh = 8.0 if crop_water_need == "High" else 5.0
    if effective_rain >= settings.DAY_HEAVY_RAIN_24H_MM or (
        sm is not None and sm >= settings.DAY_WET_SOIL_MOISTURE
    ):
        irr_status = "avoid"
        irr_key = "irrigate_avoid_wet"
        irr_kwargs = {"moisture": round(sm or 0.0, 3)}
    elif effective_rain >= wait_rain_thresh:
        irr_status = "wait"
        irr_key = "irrigate_wait_rain"
        irr_kwargs = {"rain_mm": round(effective_rain, 1)}
    else:
        irr_status = "good"
        irr_key = "irrigate_good"
        irr_kwargs = {"et0": round(max(et0, settings.DAY_IRRIGATION_ET0_MM), 1)}
    activities.append(
        ActivityAdvice(
            action="irrigation",
            status=irr_status,
            reason_key=irr_key,
            reason=render_day_message(irr_key, locale, **irr_kwargs),
        )
    )

    # 3. Spraying rule
    spray_status: DayAdviceStatus
    spray_key: str
    spray_kwargs: dict[str, Any] = {}
    if effective_rain >= settings.DAY_HEAVY_RAIN_24H_MM or wind_max >= settings.DAY_STRONG_WIND_ALERT_KMH:
        spray_status = "avoid"
        spray_key = "spray_avoid_heavy"
        spray_kwargs = {"rain_mm": round(effective_rain, 1), "wind": round(wind_max, 1)}
    elif hours_to_rain is not None and effective_rain >= settings.DAY_SPRAY_RAIN_WAIT_MM:
        spray_status = "wait"
        spray_key = "spray_wait_rain"
        spray_kwargs = {"hours": hours_to_rain}
    elif rain_day >= settings.DAY_SPRAY_RAIN_WAIT_MM:
        spray_status = "wait"
        spray_key = "spray_wait_rain"
        spray_kwargs = {"hours": 18}
    elif wind_max >= settings.DAY_SPRAY_WIND_WAIT_KMH:
        spray_status = "wait"
        spray_key = "spray_wait_wind"
        spray_kwargs = {"wind": round(wind_max, 1)}
    else:
        spray_status = "good"
        spray_key = "spray_good"
        spray_kwargs = {"wind": round(wind_max, 1)}
    activities.append(
        ActivityAdvice(
            action="spraying",
            status=spray_status,
            reason_key=spray_key,
            reason=render_day_message(spray_key, locale, **spray_kwargs),
        )
    )

    # 4. Harvest rule
    harv_status: DayAdviceStatus
    harv_key: str
    harv_kwargs: dict[str, Any] = {}
    if effective_rain >= settings.DAY_HARVEST_RAIN_AVOID_MM:
        harv_status = "avoid"
        harv_key = "harvest_avoid_rain"
        harv_kwargs = {"rain_mm": round(effective_rain, 1)}
    elif effective_rain >= settings.DAY_HARVEST_RAIN_WAIT_MM:
        harv_status = "wait"
        harv_key = "harvest_wait_rain"
        harv_kwargs = {"rain_mm": round(effective_rain, 1)}
    else:
        harv_status = "good"
        harv_key = "harvest_good"
    activities.append(
        ActivityAdvice(
            action="harvest",
            status=harv_status,
            reason_key=harv_key,
            reason=render_day_message(harv_key, locale, **harv_kwargs),
        )
    )

    # Alerts for heavy rain, heat, and strong wind
    alerts: list[DayAlert] = []
    if effective_rain >= settings.DAY_HEAVY_RAIN_24H_MM:
        alerts.append(
            DayAlert(
                code="heavy_rain",
                severity="warning",
                reason_key="alert_heavy_rain",
                message=render_day_message("alert_heavy_rain", locale, rain_mm=round(effective_rain, 1)),
            )
        )
    if temp_max is not None and temp_max >= settings.DAY_HEAT_ALERT_C:
        alerts.append(
            DayAlert(
                code="heat",
                severity="warning",
                reason_key="alert_heat",
                message=render_day_message("alert_heat", locale, temp_c=round(temp_max, 1)),
            )
        )
    if wind_max >= settings.DAY_STRONG_WIND_ALERT_KMH:
        alerts.append(
            DayAlert(
                code="strong_wind",
                severity="warning",
                reason_key="alert_strong_wind",
                message=render_day_message("alert_strong_wind", locale, wind=round(wind_max, 1)),
            )
        )

    return AdvisorDay(
        date=day.date,
        precipitation_sum_mm=day.precipitation_sum_mm,
        temp_max_c=day.temp_max_c,
        wind_speed_max_kmh=day.wind_speed_max_kmh,
        soil_moisture_mean=day.soil_moisture_mean,
        et0_sum_mm=day.et0_sum_mm,
        activities=activities,
        alerts=alerts,
    )


async def get_advisor_days(
    lat: float,
    lon: float,
    *,
    crop: str | None = None,
    locale: LangCode = "en",
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> AdvisorDaysResponse:
    """Compute deterministic good/wait/avoid farm-day schedule from Open-Meteo 7-day forecast."""
    crop_water_need: str | None = None
    normalized_crop: str | None = None
    if crop is not None and crop.strip():
        crops_map = _load_crop_ids()
        cid = crop.strip().lower()
        if cid not in crops_map:
            raise HTTPException(status_code=422, detail=f"Unknown crop id: {crop!r}")
        normalized_crop = cid
        crop_water_need = str(crops_map[cid].get("water_need", ""))

    weather = await get_weather(lat, lon, registry=registry, settings=settings, cache=cache)
    if weather.status != "ok":
        return AdvisorDaysResponse(
            status="unavailable",
            latitude=lat,
            longitude=lon,
            crop=normalized_crop,
            locale=locale,
            days=[],
            thresholds_verification="TODO-VERIFY",
            thresholds_source=THRESHOLDS_SOURCE,
            fetched_at=weather.fetched_at,
            cached=weather.cached,
            cache_age_seconds=weather.cache_age_seconds,
            detail=weather.detail,
        )

    days = [
        evaluate_day_rules(
            d,
            hourly=weather.hourly,
            locale=locale,
            settings=settings,
            crop_water_need=crop_water_need,
        )
        for d in weather.daily
    ]
    return AdvisorDaysResponse(
        status="ok",
        latitude=weather.latitude,
        longitude=weather.longitude,
        crop=normalized_crop,
        locale=locale,
        days=days,
        thresholds_verification="TODO-VERIFY",
        thresholds_source=THRESHOLDS_SOURCE,
        fetched_at=weather.fetched_at,
        cached=weather.cached,
        cache_age_seconds=weather.cache_age_seconds,
    )
