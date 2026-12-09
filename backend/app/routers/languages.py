"""Supported languages endpoint under /v1."""

from __future__ import annotations

import json

from fastapi import APIRouter

from app.config import DATA_DIR

router = APIRouter(prefix="/v1", tags=["languages"])


@router.get("/languages")
async def list_languages() -> dict:
    """Return the 5 supported languages with script, reviewed status, and provider support."""
    path = DATA_DIR / "languages.json"
    return json.loads(path.read_text(encoding="utf-8"))
