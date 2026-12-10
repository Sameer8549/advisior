"""Crop season calendar planner combining rule tables with live forecast days and ICS export."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import HTTPException

from app.config import Settings
from app.providers.registry import ProviderRegistry
from app.schemas import LangCode, PlannerIcsRequest, PlannerResponse, Season
from app.services.rules import RuleAssets, load_rule_assets
from app.services.weather import get_advisor_days


def _pick_default_sowing_date(crop: dict[str, Any], season: Season) -> date:
    today = datetime.now(UTC).date()
    win = crop.get("sowing_months", {}).get(season.value) or {}
    raw_range = win.get("range") or []
    if raw_range:
        # crops.json month indices are 0-based (e.g., 5 = June)
        cal_months = sorted({max(1, min(12, int(m) + 1)) for m in raw_range})
        if today.month in cal_months:
            return today
        future = [m for m in cal_months if m >= today.month]
        target_m = future[0] if future else cal_months[0]
        target_y = today.year if target_m >= today.month else today.year + 1
        return date(target_y, target_m, 1)
    return today


def _parse_sowing_date(raw: str | None, crop: dict[str, Any], season: Season) -> date:
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError as exc:
            raise HTTPException(
                status_code=422, detail=f"Invalid sowing_date {raw!r}; expected YYYY-MM-DD."
            ) from exc
    return _pick_default_sowing_date(crop, season)


def _find_crop(crop_id: str, assets: RuleAssets) -> dict[str, Any]:
    cid = crop_id.strip().lower()
    for crop in assets.crops:
        if str(crop.get("id", "")).lower() == cid or str(crop.get("name", "")).lower() == cid:
            return crop
    raise HTTPException(status_code=404, detail=f"Unknown crop_id {crop_id!r}.")


async def build_field_planner(
    *,
    crop_id: str,
    season: Season,
    lat: float,
    lon: float,
    lang: LangCode,
    sowing_date: str | None = None,
    registry: ProviderRegistry,
    settings: Settings,
    assets: RuleAssets | None = None,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> PlannerResponse:
    """Build crop season planner uniting rule-table windows with live forecast days."""
    rule_assets = assets or load_rule_assets()
    crop = _find_crop(crop_id, rule_assets)

    win = crop.get("sowing_months", {}).get(season.value)
    if not win:
        # Fallback to first configured sowing window for display clarity if out-of-season selected
        all_windows = crop.get("sowing_months", {})
        first_key = next(iter(all_windows.keys()), season.value)
        win = all_windows.get(first_key, {"range": [], "label": "Season mismatch — check crop guide"})
    cal_months = [max(1, min(12, int(m) + 1)) for m in (win.get("range") or [])]

    dur = crop.get("duration_days", {})
    dur_min = int(dur.get("min", 90))
    dur_max = int(dur.get("max", 120))
    sow_dt = _parse_sowing_date(sowing_date, crop, season)
    harv_start = sow_dt + timedelta(days=dur_min)
    harv_end = sow_dt + timedelta(days=dur_max)

    advisor_days = await get_advisor_days(
        lat,
        lon,
        crop=str(crop.get("id")),
        locale=lang,
        registry=registry,
        settings=settings,
        cache=cache,
    )

    localized_name = str(crop.get("names", {}).get(lang) or crop.get("name") or crop_id)
    return PlannerResponse(
        crop_id=str(crop["id"]),
        crop_name=localized_name,
        season=season,
        sowing_window_label=str(win.get("label", "")),
        sowing_months=cal_months,
        duration_days_min=dur_min,
        duration_days_max=dur_max,
        duration_label=str(dur.get("harvest", f"{dur_min}-{dur_max} days")),
        sowing_date=sow_dt.isoformat(),
        expected_harvest_start=harv_start.isoformat(),
        expected_harvest_end=harv_end.isoformat(),
        verification=str(crop.get("verification", "TODO-VERIFY")),
        rules_source=f"{rule_assets.source_file} ({crop.get('source', 'TODO-VERIFY')})",
        forecast_status="ok" if advisor_days.status == "ok" else "unavailable",
        forecast_days=[d.model_dump() for d in advisor_days.days],
        alerts=[a.model_dump() for day in advisor_days.days for a in day.alerts],
        fetched_at=advisor_days.fetched_at,
        source=f"crops.json + {advisor_days.source}",
    )


def _ics_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


async def build_planner_ics(
    req: PlannerIcsRequest,
    *,
    registry: ProviderRegistry,
    settings: Settings,
    assets: RuleAssets | None = None,
    cache: dict[str, tuple[float, Any]] | None = None,
) -> tuple[str, str]:
    """Generate RFC 5545 .ics calendar content for sowing and expected harvest windows."""
    plan = await build_field_planner(
        crop_id=req.crop_id,
        season=req.season,
        lat=req.lat,
        lon=req.lon,
        lang=req.lang,
        sowing_date=req.sowing_date,
        registry=registry,
        settings=settings,
        assets=assets,
        cache=cache,
    )
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    sow_dt = date.fromisoformat(plan.sowing_date)
    sow_end = sow_dt + timedelta(days=7)
    harv_start = date.fromisoformat(plan.expected_harvest_start)
    harv_end = date.fromisoformat(plan.expected_harvest_end) + timedelta(days=1)

    forecast_note = ""
    if plan.forecast_status == "ok" and plan.forecast_days:
        d0 = plan.forecast_days[0]
        forecast_note = f" Next forecast date: {d0.get('date')}."
    else:
        forecast_note = " Live forecast currently unavailable."

    sow_desc = _ics_escape(
        f"{plan.crop_name} ({plan.season.value}) sowing window: {plan.sowing_window_label}. "
        f"Rules: {plan.verification}.{forecast_note}"
    )
    harv_desc = _ics_escape(
        f"Expected harvest window ({plan.duration_label}) for {plan.crop_name} sown {plan.sowing_date}."
    )

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Advisior Crop Advisor//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:sow-{plan.crop_id}-{plan.sowing_date}@advisior.local",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{sow_dt.strftime('%Y%m%d')}",
        f"DTEND;VALUE=DATE:{sow_end.strftime('%Y%m%d')}",
        f"SUMMARY:{_ics_escape(f'{req.field_label}: Sow {plan.crop_name}')}",
        f"DESCRIPTION:{sow_desc}",
        "END:VEVENT",
        "BEGIN:VEVENT",
        f"UID:harv-{plan.crop_id}-{plan.expected_harvest_start}@advisior.local",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{harv_start.strftime('%Y%m%d')}",
        f"DTEND;VALUE=DATE:{harv_end.strftime('%Y%m%d')}",
        f"SUMMARY:{_ics_escape(f'{req.field_label}: Harvest {plan.crop_name}')}",
        f"DESCRIPTION:{harv_desc}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n", f"crop-advisor-{plan.crop_id}.ics"
