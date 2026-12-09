"""Weather forecast, seasonal outlook, and deterministic day-advisory endpoints under /v1."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.config import get_settings
from app.schemas import (
    AdvisorDaysResponse,
    LangCode,
    NormalizedSeason,
    OutlookResponse,
    WeatherResponse,
)
from app.services.weather import get_advisor_days, get_outlook, get_weather

router = APIRouter(prefix="/v1", tags=["weather"])


@router.get("/weather", response_model=WeatherResponse)
async def weather_forecast(
    request: Request,
    lat: Annotated[float, Query(..., ge=-90.0, le=90.0)],
    lon: Annotated[float, Query(..., ge=-180.0, le=180.0)],
) -> WeatherResponse:
    """Return 7-day Open-Meteo hourly/daily forecast cached 15 minutes."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    return await get_weather(lat, lon, registry=registry, settings=settings, cache=cache)


@router.get("/outlook", response_model=OutlookResponse)
async def historical_outlook(
    request: Request,
    lat: Annotated[float, Query(..., ge=-90.0, le=90.0)],
    lon: Annotated[float, Query(..., ge=-180.0, le=180.0)],
    season: Annotated[NormalizedSeason, Query(...)],
) -> OutlookResponse:
    """Return 7-year seasonal historical rainfall mean & low/medium/high bucket cached 24 hours."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    return await get_outlook(lat, lon, season, registry=registry, settings=settings, cache=cache)


@router.get("/advisor/days", response_model=AdvisorDaysResponse)
async def advisor_days(
    request: Request,
    lat: Annotated[float, Query(..., ge=-90.0, le=90.0)],
    lon: Annotated[float, Query(..., ge=-180.0, le=180.0)],
    crop: Annotated[str | None, Query()] = None,
    locale: Annotated[LangCode, Query()] = "en",
) -> AdvisorDaysResponse:
    """Return deterministic 7-day good/wait/avoid schedule and alerts (no LLM)."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    return await get_advisor_days(
        lat,
        lon,
        crop=crop,
        locale=locale,
        registry=registry,
        settings=settings,
        cache=cache,
    )
