"""Mandi prices and APMC market endpoints under /v1."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.config import get_settings
from app.schemas import LangCode, MandiMarketsResponse, MandiPricesResponse
from app.services.mandi import get_mandi_markets, get_mandi_prices

router = APIRouter(prefix="/v1/mandi", tags=["mandi"])


@router.get("/prices", response_model=MandiPricesResponse)
async def mandi_prices(
    request: Request,
    state: Annotated[str, Query()] = "Karnataka",
    district: Annotated[str, Query()] = "",
    commodity: Annotated[str, Query()] = "",
    lat: Annotated[float | None, Query(ge=-90.0, le=90.0)] = None,
    lon: Annotated[float | None, Query(ge=-180.0, le=180.0)] = None,
    locale: Annotated[LangCode, Query()] = "en",
) -> MandiPricesResponse:
    """Return latest Agmarknet daily prices + official MSP (never feeds crop ranking)."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    return await get_mandi_prices(
        state=state,
        district=district,
        commodity=commodity,
        lat=lat,
        lon=lon,
        locale=locale,
        registry=registry,
        settings=settings,
        cache=cache,
    )


@router.get("/markets", response_model=MandiMarketsResponse)
async def mandi_markets(
    request: Request,
    state: Annotated[str, Query()] = "Karnataka",
    district: Annotated[str, Query()] = "",
) -> MandiMarketsResponse:
    """Return distinct APMC market names reported by Agmarknet for the district."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    return await get_mandi_markets(
        state=state,
        district=district,
        registry=registry,
        settings=settings,
        cache=cache,
    )
