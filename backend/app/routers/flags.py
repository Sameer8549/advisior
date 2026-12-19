"""Public read-only feature flags endpoint for frontend gating."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.config import get_settings
from app.services.feature_flags import resolve_feature_flags

router = APIRouter(prefix="/v1", tags=["flags"])


@router.get("/flags")
async def get_feature_flags(request: Request) -> dict[str, object]:
    """Return validated effective feature flags (no secrets or internal hostnames)."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    return resolve_feature_flags(settings)
