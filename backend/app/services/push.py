"""VAPID Web Push reminder evaluation & guarded dispatcher (requires verified persistent store)."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from app.config import Settings
from app.providers.registry import ProviderRegistry
from app.services.rules import load_rule_assets
from app.services.storage import StorageAdapter
from app.services.weather import get_advisor_days

logger = logging.getLogger("advisior.push")

IOS_PWA_NOTE = "iOS Safari requires adding Crop Advisor to the Home Screen (PWA installed) to allow Web Push."


def get_push_disabled_reason(settings: Settings) -> str:
    if not settings.VAPID_PUBLIC_KEY.strip() or not settings.VAPID_PRIVATE_KEY.strip():
        return "VAPID keys are not configured."
    if not settings.PERSISTENT_STORE_VERIFIED:
        return (
            "Web Push dispatch is disabled because Catalyst AppSail local disk is ephemeral and a "
            "persistent store (e.g. Catalyst Data Store) is not verified."
        )
    return ""


async def compute_pending_reminders(
    storage: StorageAdapter,
    *,
    registry: ProviderRegistry,
    settings: Settings,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build sowing-window and weather-alert push payloads for active subscriptions."""
    subs = storage.list_push_subscriptions()
    if not subs:
        return []

    assets = load_rule_assets()
    crop_map = {str(c["id"]).lower(): c for c in assets.crops}
    now_month_0 = datetime.now(UTC).month - 1
    reminders: list[dict[str, Any]] = []

    for sub in subs:
        lang = str(sub.get("lang") or "en")
        crop_id = str(sub.get("crop_id") or "ragi").lower()
        season = str(sub.get("season") or "kharif").lower()
        lat = float(sub["lat_round"])
        lon = float(sub["lon_round"])

        crop = crop_map.get(crop_id)
        crop_name = str(crop.get("names", {}).get(lang) or crop.get("name")) if crop else crop_id
        sow_months = crop.get("sowing_months", {}).get(season, {}).get("range", []) if crop else []
        in_sow_window = now_month_0 in {int(m) for m in sow_months}

        days_res = await get_advisor_days(
            lat,
            lon,
            crop=crop_id,
            locale=lang,  # type: ignore[arg-type]
            registry=registry,
            settings=settings,
            cache=cache,
        )
        alerts = [a.message for day in days_res.days for a in day.alerts] if days_res.status == "ok" else []
        today_sow = None
        if days_res.status == "ok" and days_res.days:
            for act in days_res.days[0].activities:
                if act.action == "sowing":
                    today_sow = act.status

        if not in_sow_window and not alerts:
            continue

        parts: list[str] = []
        if in_sow_window:
            parts.append(f"{crop_name} sowing window active ({today_sow or 'check forecast'}).")
        if alerts:
            parts.append(alerts[0])

        reminders.append(
            {
                "subscription": {
                    "endpoint": sub["endpoint"],
                    "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]},
                },
                "payload": {
                    "title": f"Crop Advisor: {crop_name}",
                    "body": " ".join(parts),
                    "source": "Open-Meteo + crops.json",
                    "timestamp": datetime.now(UTC).isoformat(),
                },
            }
        )
    return reminders


def _default_webpush_sender(
    subscription_info: dict[str, Any],
    data: str,
    vapid_private_key: str,
    vapid_claims: dict[str, str],
) -> None:
    from pywebpush import webpush

    webpush(
        subscription_info=subscription_info,
        data=data,
        vapid_private_key=vapid_private_key,
        vapid_claims=vapid_claims,
        ttl=3600,
    )


async def dispatch_due_push_reminders(
    storage: StorageAdapter,
    *,
    registry: ProviderRegistry,
    settings: Settings,
    sender: Callable[[dict[str, Any], str, str, dict[str, str]], None] = _default_webpush_sender,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate and send Web Push reminders only when push_effectively_enabled is True."""
    if not settings.push_effectively_enabled:
        return {
            "enabled": False,
            "sent": 0,
            "skipped_reason": get_push_disabled_reason(settings),
        }

    reminders = await compute_pending_reminders(storage, registry=registry, settings=settings, cache=cache)
    sent = 0
    failed = 0
    for item in reminders:
        try:
            sender(
                item["subscription"],
                json.dumps(item["payload"], ensure_ascii=False),
                settings.VAPID_PRIVATE_KEY,
                {"sub": settings.VAPID_SUBJECT},
            )
            sent += 1
        except Exception as exc:
            failed += 1
            resp = getattr(exc, "response", None)
            if (
                type(exc).__name__ == "WebPushException"
                and resp is not None
                and resp.status_code in (404, 410)
            ):
                storage.delete_push_subscription(str(item["subscription"]["endpoint"]))
            else:
                logger.warning("Push dispatch error: %s", exc)
    return {"enabled": True, "evaluated": len(reminders), "sent": sent, "failed": failed}
