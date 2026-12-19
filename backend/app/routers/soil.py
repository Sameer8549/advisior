"""Soil estimation routes backed by pre-sampled ISRIC SoilGrids 2.0 India grid."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.schemas import SoilEstimateResponse
from app.services.soil_estimate import estimate_soil

router = APIRouter(prefix="/v1/soil", tags=["soil"])


@router.get("/estimate", response_model=SoilEstimateResponse)
async def get_soil_estimate(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
) -> SoilEstimateResponse:
    """Return pre-sampled SoilGrids estimates by depth, texture class, and suggested soil tile."""
    return estimate_soil(lat=lat, lon=lon)
