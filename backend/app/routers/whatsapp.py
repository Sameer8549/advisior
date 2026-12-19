"""WhatsApp webhook router (disabled behind WHATSAPP_ENABLED feature flag)."""

from __future__ import annotations

import logging
import re
import secrets
from urllib.parse import parse_qsl

from fastapi import APIRouter, HTTPException, Request, Response

from app.config import get_settings
from app.services.whatsapp_bot import WhatsAppRateLimiter, handle_inbound_message
from app.services.whatsapp_media import get_media_store
from app.services.whatsapp_providers import build_whatsapp_adapter, hash_phone

logger = logging.getLogger("advisior.whatsapp.router")
_MEDIA_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")

router = APIRouter(prefix="/v1/whatsapp", tags=["whatsapp"])

# Per-process fallback salt only when WHATSAPP_PHONE_HASH_SALT is unset in dev/tests.
_EPHEMERAL_SALT = secrets.token_hex(32)


def _effective_salt(settings_salt: str) -> str:
    return settings_salt.strip() or _EPHEMERAL_SALT


def _get_adapter(request: Request, settings):
    override = getattr(request.app.state, "whatsapp_adapter", None)
    if override is not None:
        return override
    return build_whatsapp_adapter(settings)


def _get_limiters(request: Request, settings) -> tuple[WhatsAppRateLimiter, WhatsAppRateLimiter]:
    msg_lim = getattr(request.app.state, "whatsapp_msg_limiter", None)
    media_lim = getattr(request.app.state, "whatsapp_media_limiter", None)
    if msg_lim is None:
        msg_lim = WhatsAppRateLimiter(
            max_requests=settings.WHATSAPP_RATE_LIMIT_PER_MIN, window_seconds=60.0
        )
        request.app.state.whatsapp_msg_limiter = msg_lim
    if media_lim is None:
        media_lim = WhatsAppRateLimiter(
            max_requests=settings.WHATSAPP_MEDIA_RATE_LIMIT_PER_MIN, window_seconds=60.0
        )
        request.app.state.whatsapp_media_limiter = media_lim
    return msg_lim, media_lim


@router.get("/webhook")
async def whatsapp_webhook_verify(request: Request) -> Response:
    """Handle Meta GET webhook verification challenge when WHATSAPP_ENABLED=true."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    if not settings.WHATSAPP_ENABLED:
        raise HTTPException(status_code=404, detail="WhatsApp webhook is disabled.")
    adapter = _get_adapter(request, settings)
    challenge = adapter.verify_challenge(request.query_params)
    if challenge is None:
        raise HTTPException(status_code=403, detail="Webhook verification failed.")
    return Response(content=challenge, media_type="text/plain")


@router.post("/webhook")
async def whatsapp_webhook_receive(request: Request) -> dict[str, object]:
    """Verify signature, enforce idempotency & rate limits, and dispatch WhatsApp turn."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    if not settings.WHATSAPP_ENABLED:
        raise HTTPException(status_code=404, detail="WhatsApp webhook is disabled.")

    raw_body = await request.body()
    content_type = (request.headers.get("content-type") or "").lower()
    form_params: dict[str, str] = {}
    if "application/x-www-form-urlencoded" in content_type:
        try:
            form_params = dict(parse_qsl(raw_body.decode("utf-8"), keep_blank_values=True))
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="Invalid form encoding.") from exc

    adapter = _get_adapter(request, settings)
    if not adapter.verify_signature(
        raw_body=raw_body,
        headers=dict(request.headers),
        request_url=str(request.url),
        form_params=form_params,
    ):
        logger.warning(
            "Rejected WhatsApp webhook with invalid signature (provider=%s).",
            adapter.provider_name,
        )
        raise HTTPException(status_code=403, detail="Invalid webhook signature.")

    messages = adapter.parse_inbound(raw_body=raw_body, form_params=form_params)
    if not messages:
        return {"status": "ignored", "processed": 0, "duplicates": 0}

    storage = request.app.state.storage
    registry = request.app.state.providers
    salt = _effective_salt(settings.WHATSAPP_PHONE_HASH_SALT)
    msg_limiter, media_limiter = _get_limiters(request, settings)

    processed = 0
    duplicates = 0
    rate_limited = 0

    for msg in messages:
        msg_key = f"{msg.provider}:{msg.message_id}"
        if not storage.claim_whatsapp_message(msg_key, ttl_hours=settings.WHATSAPP_SEEN_TTL_HOURS):
            duplicates += 1
            continue

        phone_hash = hash_phone(msg.sender_phone, salt)
        if not msg_limiter.allow(phone_hash):
            rate_limited += 1
            continue
        if msg.kind == "audio" and not media_limiter.allow(phone_hash):
            rate_limited += 1
            continue

        await handle_inbound_message(
            msg,
            phone_hash=phone_hash,
            adapter=adapter,
            storage=storage,
            registry=registry,
            settings=settings,
        )
        processed += 1

    return {
        "status": "ok",
        "processed": processed,
        "duplicates": duplicates,
        "rate_limited": rate_limited,
    }


@router.get("/media/{token}.png")
async def whatsapp_media_png(token: str) -> Response:
    """Serve short-lived opaque-token PNG cards for Twilio WhatsApp MediaUrl delivery."""
    if not _MEDIA_TOKEN_RE.match(token):
        raise HTTPException(status_code=404, detail="Media not found.")
    item = get_media_store().get(token)
    if item is None:
        raise HTTPException(status_code=404, detail="Media expired or not found.")
    content, mime = item
    return Response(
        content=content,
        media_type=mime,
        headers={"Cache-Control": "private, max-age=300"},
    )
