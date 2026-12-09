"""Crop recommendation and catalog endpoints under /v1."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.config import get_settings
from app.schemas import RecommendRequest, RecommendResponse
from app.services.rules import load_rule_assets, recommend_crops

router = APIRouter(prefix="/v1", tags=["crops"])


@router.get("/crops")
async def list_crops(request: Request) -> dict:
    """Return configured crop rules with verification and source metadata."""
    assets = getattr(request.app.state, "rule_assets", None) or load_rule_assets()
    return {
        "rules_version": assets.rules_version,
        "source": assets.source_file,
        "source_note": assets.source_note,
        "count": len(assets.crops),
        "crops": assets.crops,
    }


@router.post("/recommend", response_model=RecommendResponse)
async def recommend(payload: RecommendRequest, request: Request) -> RecommendResponse:
    """Return deterministic top-3 crop recommendations and exclusions."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    assets = getattr(request.app.state, "rule_assets", None) or load_rule_assets()
    model_status = getattr(request.app.state, "model_status", None)
    return recommend_crops(
        payload,
        settings=settings,
        assets=assets,
        model_status=model_status,
    )
