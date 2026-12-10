"""Web Push subscription and status endpoints under /v1."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.config import get_settings
from app.schemas import PushStatusResponse, PushSubscribeRequest, PushUnsubscribeRequest
from app.services.push import IOS_PWA_NOTE, get_push_disabled_reason
from app.services.storage import build_storage_adapter

router = APIRouter(prefix="/v1", tags=["push"])


def _get_storage(request: Request):
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        settings = getattr(request.app.state, "settings", None) or get_settings()
        storage = build_storage_adapter(settings)
        request.app.state.storage = storage
    return storage


@router.get("/push/status", response_model=PushStatusResponse)
async def push_status(request: Request) -> PushStatusResponse:
    """Report Web Push VAPID and persistent-store readiness status."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    storage = _get_storage(request)
    pstatus = storage.persistence_status()
    subs = storage.list_push_subscriptions()
    return PushStatusResponse(
        push_enabled=settings.push_effectively_enabled,
        vapid_configured=bool(settings.VAPID_PUBLIC_KEY.strip() and settings.VAPID_PRIVATE_KEY.strip()),
        vapid_public_key=settings.VAPID_PUBLIC_KEY.strip(),
        persistent_store_verified=bool(pstatus["persistent_verified"]),
        storage_backend=str(pstatus["backend"]),
        data_loss_risk=bool(pstatus["data_loss_risk"]),
        ios_pwa_note=IOS_PWA_NOTE,
        disabled_reason=get_push_disabled_reason(settings),
        subscriptions_count=len(subs),
    )


@router.post("/push/subscribe")
async def push_subscribe(payload: PushSubscribeRequest, request: Request) -> dict[str, object]:
    """Store an anonymous Web Push subscription via StorageAdapter."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    storage = _get_storage(request)
    sub_id = storage.upsert_push_subscription(payload)
    return {
        "ok": True,
        "id": sub_id,
        "push_enabled": settings.push_effectively_enabled,
        "disabled_reason": get_push_disabled_reason(settings),
    }


@router.delete("/push/unsubscribe")
async def push_unsubscribe(payload: PushUnsubscribeRequest, request: Request) -> dict[str, object]:
    """Delete a stored Web Push subscription by endpoint."""
    storage = _get_storage(request)
    deleted = storage.delete_push_subscription(payload.endpoint)
    return {"ok": True, "deleted": deleted}
