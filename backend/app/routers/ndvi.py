"""Flag-gated Satellite NDVI endpoint (CDSE Sentinel-2 L2A, polygons never stored)."""

from __future__ import annotations

import logging

import httpx
from fastapi import APIRouter, HTTPException, Request

from app.services.ndvi import (
    NdviRequest,
    NdviResponse,
    PolygonValidationError,
    fetch_polygon_ndvi,
)

logger = logging.getLogger("advisior.routers.ndvi")
router = APIRouter(prefix="/v1/field", tags=["ndvi"])


@router.post("/ndvi", response_model=NdviResponse)
async def post_field_ndvi(payload: NdviRequest, request: Request) -> NdviResponse:
    """Compute cloud-filtered Sentinel-2 L2A NDVI stats for a plot polygon (no DB storage)."""
    settings = request.app.state.settings
    if not settings.SATELLITE_NDVI_ENABLED:
        raise HTTPException(status_code=404, detail="Satellite NDVI feature is disabled.")

    storage = getattr(request.app.state, "storage", None)
    try:
        result = await fetch_polygon_ndvi(payload, settings=settings, storage=storage)
    except PolygonValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code if exc.response is not None else 502
        logger.warning("CDSE NDVI upstream HTTP error status=%s", status)
        raise HTTPException(
            status_code=503,
            detail="Satellite NDVI provider temporarily unavailable.",
        ) from exc
    except (httpx.RequestError, RuntimeError) as exc:
        logger.warning("CDSE NDVI upstream failure type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Satellite NDVI provider temporarily unavailable.",
        ) from exc

    if result.status == "unavailable":
        raise HTTPException(status_code=503, detail=result.reason or "Satellite NDVI unavailable.")
    return result
