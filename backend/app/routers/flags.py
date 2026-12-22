"""Public read-only feature flags and runtime non-secret config endpoints."""

from __future__ import annotations

import re

from fastapi import APIRouter, Request

from app.config import Settings, get_settings
from app.schemas import PublicConfigResponse, PublicWhatsAppConfig
from app.services.feature_flags import resolve_feature_flags

router = APIRouter(prefix="/v1", tags=["flags"])

_NON_DIGITS_RE = re.compile(r"\D+")


def _build_public_whatsapp_config(settings: Settings) -> PublicWhatsAppConfig:
    """Derive non-secret public WhatsApp link config from backend settings."""
    mode = "sandbox" if settings.WHATSAPP_SANDBOX else "production"
    # Never expose sandbox mode on a deployed production backend unless explicitly opted in for a demo.
    if settings.APP_ENV == "production" and mode == "sandbox" and not settings.WHATSAPP_ALLOW_SANDBOX_IN_PROD:
        return PublicWhatsAppConfig(enabled=False, mode="production", number="", prefill="")

    digits = _NON_DIGITS_RE.sub("", settings.WHATSAPP_PUBLIC_NUMBER or "")
    if not settings.WHATSAPP_ENABLED or len(digits) < 7:
        return PublicWhatsAppConfig(enabled=False, mode=mode, number="", prefill="")

    if mode == "sandbox":
        join_phrase = (settings.WHATSAPP_SANDBOX_JOIN_PHRASE or "").strip()
        if not join_phrase:
            return PublicWhatsAppConfig(enabled=False, mode="sandbox", number="", prefill="")
        return PublicWhatsAppConfig(enabled=True, mode="sandbox", number=digits, prefill=join_phrase)

    return PublicWhatsAppConfig(enabled=True, mode="production", number=digits, prefill="hi")


@router.get("/flags")
async def get_feature_flags(request: Request) -> dict[str, object]:
    """Return validated effective feature flags (no secrets or internal hostnames)."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    return resolve_feature_flags(settings)


@router.get("/config/public", response_model=PublicConfigResponse)
async def get_public_config(request: Request) -> PublicConfigResponse:
    """Return non-secret runtime frontend configuration (safe default: disabled)."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    return PublicConfigResponse(whatsapp=_build_public_whatsapp_config(settings))
