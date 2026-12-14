"""GET and POST /v1/insights endpoint returning multi-block historical & soil-climate insights."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.config import get_settings
from app.schemas import (
    InsightsRequest,
    InsightsResponse,
    LangCode,
    NormalizedSeason,
    NormalizedSoil,
    Season,
    SoilType,
)
from app.services.insights import get_insights
from app.services.storage import build_storage_adapter

router = APIRouter(prefix="/v1", tags=["insights"])


def _resolve_deps(request: Request):
    settings = getattr(request.app.state, "settings", None) or get_settings()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        storage = build_storage_adapter(settings)
        request.app.state.storage = storage
    return settings, registry, cache, storage


@router.get("/insights", response_model=InsightsResponse)
async def insights_get(
    request: Request,
    crop_id: Annotated[str, Query(..., min_length=1, max_length=40)],
    lat: Annotated[float, Query(ge=-90.0, le=90.0)] = 12.9716,
    lon: Annotated[float, Query(ge=-180.0, le=180.0)] = 77.5946,
    state: Annotated[str, Query(min_length=1, max_length=64)] = "Karnataka",
    district: Annotated[str, Query(min_length=1, max_length=64)] = "Bengaluru",
    season: Annotated[NormalizedSeason, Query()] = Season.KHARIF,
    soil: Annotated[NormalizedSoil, Query()] = SoilType.BLACK,
    locale: Annotated[LangCode, Query()] = "en",
) -> InsightsResponse:
    """Return independent rainfall, dry-spell, official yield, price, and soil-profile insights."""
    settings, registry, cache, storage = _resolve_deps(request)
    req = InsightsRequest(
        crop_id=crop_id,
        lat=lat,
        lon=lon,
        state=state,
        district=district,
        season=season,
        soil=soil,
        locale=locale,
    )
    return await get_insights(
        req,
        registry=registry,
        settings=settings,
        cache=cache,
        storage=storage,
    )


@router.post("/insights", response_model=InsightsResponse)
async def insights_post(
    payload: InsightsRequest,
    request: Request,
) -> InsightsResponse:
    """Return independent insights including optional SoilTest summary via POST."""
    settings, registry, cache, storage = _resolve_deps(request)
    return await get_insights(
        payload,
        registry=registry,
        settings=settings,
        cache=cache,
        storage=storage,
    )
