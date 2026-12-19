"""Planner calendar, ICS export, and saved fields endpoints under /v1."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, Response

from app.config import get_settings
from app.schemas import (
    FieldActionStateOut,
    FieldActionStateRequest,
    FieldSeasonHistoryCreate,
    FieldSeasonHistoryOut,
    FieldStageUpdate,
    FieldTodayResponse,
    LangCode,
    PlannerIcsRequest,
    PlannerResponse,
    SavedFieldCreate,
    SavedFieldOut,
    Season,
)
from app.services.field_today import build_field_today
from app.services.planner import build_field_planner, build_planner_ics
from app.services.rules import load_rule_assets
from app.services.storage import build_storage_adapter

router = APIRouter(prefix="/v1", tags=["planner"])


def _get_storage(request: Request):
    storage = getattr(request.app.state, "storage", None)
    if storage is None:
        settings = getattr(request.app.state, "settings", None) or get_settings()
        storage = build_storage_adapter(settings)
        request.app.state.storage = storage
    return storage


@router.post("/fields", response_model=SavedFieldOut)
async def create_saved_field(payload: SavedFieldCreate, request: Request) -> SavedFieldOut:
    """Save an anonymous field profile through the configured storage adapter."""
    storage = _get_storage(request)
    return storage.save_field(payload)


@router.get("/fields", response_model=list[SavedFieldOut])
async def list_saved_fields(
    request: Request,
    anonymous_id: Annotated[str, Query(min_length=6, max_length=64)],
) -> list[SavedFieldOut]:
    """List anonymous saved fields for a client ID."""
    storage = _get_storage(request)
    return storage.list_fields(anonymous_id)


@router.get("/field/{field_id}/today", response_model=FieldTodayResponse)
async def get_field_today(
    field_id: str,
    request: Request,
    lang: LangCode = "en",
) -> FieldTodayResponse:
    """Return growth stage timeline and at most 3 deterministic daily actions for a saved field."""
    storage = _get_storage(request)
    field = storage.get_field(field_id)
    if field is None:
        raise HTTPException(status_code=404, detail="Saved field not found.")
    settings = getattr(request.app.state, "settings", None) or get_settings()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    return await build_field_today(
        field=field,
        lang=lang,
        registry=registry,
        settings=settings,
        storage=storage,
        cache=cache,
    )


@router.patch("/field/{field_id}/stage", response_model=SavedFieldOut)
async def patch_field_stage(
    field_id: str,
    payload: FieldStageUpdate,
    request: Request,
) -> SavedFieldOut:
    """Allow the farmer to correct the crop growth stage or sowing date for a saved field."""
    storage = _get_storage(request)
    updated = storage.update_field_stage(field_id, payload)
    if updated is None:
        raise HTTPException(status_code=404, detail="Saved field not found.")
    return updated


@router.post("/field/{field_id}/actions/state", response_model=FieldActionStateOut)
async def post_field_action_state(
    field_id: str,
    payload: FieldActionStateRequest,
    request: Request,
) -> FieldActionStateOut:
    """Persist Done / Snooze 1 day / Not relevant state for a field's daily action."""
    storage = _get_storage(request)
    if storage.get_field(field_id) is None:
        raise HTTPException(status_code=404, detail="Saved field not found.")
    return storage.upsert_action_state(field_id, payload)


@router.post("/field/{field_id}/history", response_model=FieldSeasonHistoryOut)
async def post_field_season_history(
    field_id: str,
    payload: FieldSeasonHistoryCreate,
    request: Request,
) -> FieldSeasonHistoryOut:
    """Store post-harvest check-in outcome for past-season memory."""
    storage = _get_storage(request)
    if storage.get_field(field_id) is None:
        raise HTTPException(status_code=404, detail="Saved field not found.")
    return storage.record_field_history(field_id, payload)


@router.get("/planner", response_model=PlannerResponse)
async def get_planner(
    request: Request,
    crop_id: str | None = None,
    season: Season | None = None,
    lat: Annotated[float | None, Query(ge=-90.0, le=90.0)] = None,
    lon: Annotated[float | None, Query(ge=-180.0, le=180.0)] = None,
    lang: LangCode = "en",
    sowing_date: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")] = None,
    field_id: str | None = None,
) -> PlannerResponse:
    """Return rule-table sowing/harvest season calendar combined with live Open-Meteo forecast days."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    assets = getattr(request.app.state, "rule_assets", None) or load_rule_assets()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    storage = _get_storage(request)

    saved = storage.get_field(field_id) if field_id else None
    resolved_crop = crop_id or (saved.crop_id if saved else "ragi")
    resolved_season = season or (saved.season if saved else Season.KHARIF)
    resolved_lat = lat if lat is not None else (saved.lat_round if saved else 12.9716)
    resolved_lon = lon if lon is not None else (saved.lon_round if saved else 77.5946)
    resolved_sowing = sowing_date or (saved.sowing_date if saved else None)

    return await build_field_planner(
        crop_id=resolved_crop,
        season=resolved_season,
        lat=resolved_lat,
        lon=resolved_lon,
        lang=lang,
        sowing_date=resolved_sowing,
        registry=registry,
        settings=settings,
        assets=assets,
        cache=cache,
    )


@router.post("/planner/ics")
async def export_planner_ics(payload: PlannerIcsRequest, request: Request) -> Response:
    """Generate and return a downloadable RFC 5545 .ics calendar file."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    assets = getattr(request.app.state, "rule_assets", None) or load_rule_assets()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)

    ics_body, filename = await build_planner_ics(
        payload,
        registry=registry,
        settings=settings,
        assets=assets,
        cache=cache,
    )
    return Response(
        content=ics_body,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
