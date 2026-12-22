"""Feedback, aggregate stats, localized share text, and official KVK link endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from app.config import get_settings
from app.schemas import (
    FeedbackRequest,
    FeedbackResponse,
    KvkDirectoryResponse,
    LangCode,
    ShareTextResponse,
    StatsResponse,
)
from app.services.community import build_share_text, get_kvk_directory
from app.services.storage import build_storage_adapter

router = APIRouter(prefix="/v1", tags=["community"])


def _get_storage(request: Request):
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        settings = getattr(request.app.state, "settings", None) or get_settings()
        storage = build_storage_adapter(settings)
        request.app.state.storage = storage
    return storage


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(payload: FeedbackRequest, request: Request) -> FeedbackResponse:
    """Record anonymous helpfulness/rating feedback with zero PII (honest pilot guard)."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    if settings.persistent_writes_disabled:
        return FeedbackResponse(
            ok=True,
            stored=False,
            id="not-stored",
            created_at=datetime.now(tz=UTC).isoformat(),
            note="Not stored in this pilot until persistent storage (Catalyst Data Store) is verified.",
        )
    storage = _get_storage(request)
    fid, created = storage.record_feedback(payload)
    return FeedbackResponse(ok=True, stored=True, id=fid, created_at=created)


@router.get("/stats", response_model=StatsResponse)
async def get_stats(request: Request) -> StatsResponse:
    """Return strictly aggregate usage/feedback stats (disabled without verified prod storage)."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    if settings.persistent_writes_disabled:
        raise HTTPException(
            status_code=503,
            detail="Stats are disabled in this pilot until persistent storage is verified.",
        )
    storage = _get_storage(request)
    return storage.get_aggregate_stats()


@router.get("/share/text", response_model=ShareTextResponse)
async def share_text(
    request: Request,
    crop_id: Annotated[str, Query(min_length=1, max_length=40)],
    fit: Annotated[int, Query(ge=1, le=5)] = 5,
    soil: str = "black",
    season: str = "kharif",
    rain: str = "medium",
    water: str = "rainfed",
    lang: LangCode = "en",
    app_url: str = "",
) -> ShareTextResponse:
    """Return short localized share text paired with frontend Canvas image generation."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    return build_share_text(
        crop_id=crop_id,
        fit=fit,
        soil=soil,
        season=season,
        rain=rain,
        water=water,
        lang=lang,
        settings=settings,
        app_url=app_url,
    )


@router.get("/kvk", response_model=KvkDirectoryResponse)
async def kvk_directory(lang: LangCode = "en") -> KvkDirectoryResponse:
    """Link to the verified official ICAR KVK directory without fabricating coordinates."""
    return get_kvk_directory(lang)
