"""Unit tests for Saved Field Today actions, growth stages, override, offline states, and history."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas import (
    DailyWeatherSummary,
    FieldActionStateOut,
    FieldActionStateRequest,
    FieldSeasonHistoryCreate,
    FieldStageUpdate,
    RainLevel,
    SavedFieldCreate,
    Season,
    SoilType,
    WaterSource,
)
from app.services.field_today import compute_crop_stage, evaluate_today_actions
from app.services.storage import SQLiteStorageAdapter

FORBIDDEN_CHEM_RE = re.compile(
    r"\b(ml/l|kg/ha|g/l|urea|dap|mop|npk|glyphosate|chlorpyrifos|imidacloprid|mancozeb|carbendazim|dosage|dose)\b",
    re.IGNORECASE,
)


def _day(
    *,
    rain: float = 0.0,
    tmax: float = 30.0,
    tmin: float = 20.0,
    wind: float = 8.0,
    sm: float | None = 0.22,
    et0: float | None = 3.5,
) -> DailyWeatherSummary:
    return DailyWeatherSummary(
        date="2026-12-19",
        precipitation_sum_mm=rain,
        temp_max_c=tmax,
        temp_min_c=tmin,
        wind_speed_max_kmh=wind,
        soil_moisture_mean=sm,
        et0_sum_mm=et0,
    )


def test_growth_stage_computation_override_and_missing_sowing() -> None:
    # Missing sowing date -> None, never guessed
    days, stage, src, spans, ver, due = compute_crop_stage("ragi", None, None, today_date=date(2026, 8, 1))
    assert days is None
    assert stage is None
    assert src == "missing_sowing_date"
    assert len(spans) == 5
    assert ver == "TODO-VERIFY"
    assert due is False

    # Day 10 -> germination
    days, stage, src, _, _, due = compute_crop_stage("ragi", "2026-07-23", None, today_date=date(2026, 8, 1))
    assert days == 10
    assert stage == "germination"
    assert src == "computed_from_sowing_date"
    assert due is False

    # Farmer override wins
    days, stage, src, _, _, _ = compute_crop_stage(
        "ragi", "2026-07-23", "flowering", today_date=date(2026, 8, 1)
    )
    assert days == 10
    assert stage == "flowering"
    assert src == "farmer_override"

    # Past max duration -> maturity + harvest_checkin_due
    days, stage, src, _, _, due = compute_crop_stage("ragi", "2026-01-01", None, today_date=date(2026, 8, 1))
    assert days is not None and days > 120
    assert stage == "maturity"
    assert due is True


def test_every_deterministic_rule_priority_cap_and_zero_chemicals() -> None:
    s = Settings()
    now = datetime(2026, 12, 19, 6, 0, tzinfo=UTC)

    # 1. Heavy rain + wind + heat -> top 3 alerts only, capped at 3
    acts = evaluate_today_actions(
        stage="vegetative",
        today_day=_day(rain=45.0, tmax=40.0, tmin=2.0, wind=38.0, sm=0.45),
        settings=s,
        lang="en",
        fetched_at=now.isoformat(),
        cached=False,
        cache_age_seconds=0.0,
        now_dt=now,
    )
    assert len(acts) == 3
    assert [a.key for a in acts] == ["heavy_rain_alert", "frost_alert", "heat_alert"]
    for a in acts:
        assert a.verification == "TODO-VERIFY"
        assert a.source == "Open-Meteo 7-day forecast"
        assert not FORBIDDEN_CHEM_RE.search(a.title + " " + a.reason)

    # 2. Maturity dry day -> harvest_good + spray_window_ok + field_work_window
    acts_h = evaluate_today_actions(
        stage="maturity",
        today_day=_day(rain=0.0, tmax=29.0, tmin=18.0, wind=6.0, sm=0.20, et0=3.5),
        settings=s,
        lang="en",
        fetched_at=now.isoformat(),
        cached=False,
        cache_age_seconds=0.0,
        now_dt=now,
    )
    assert [a.key for a in acts_h] == ["harvest_good", "spray_window_ok", "field_work_window"]
    for a in acts_h:
        assert not FORBIDDEN_CHEM_RE.search(a.title + " " + a.reason)

    # 3. Maturity rainy day -> harvest_wait + skip_irrigation + spray_hold
    acts_hr = evaluate_today_actions(
        stage="maturity",
        today_day=_day(rain=14.0, tmax=27.0, tmin=19.0, wind=10.0, sm=0.35),
        settings=s,
        lang="en",
        fetched_at=now.isoformat(),
        cached=False,
        cache_age_seconds=0.0,
        now_dt=now,
    )
    assert [a.key for a in acts_hr] == ["harvest_wait", "skip_irrigation", "spray_hold"]

    # 4. Dry + high ET0 -> irrigate
    acts_irr = evaluate_today_actions(
        stage="vegetative",
        today_day=_day(rain=0.0, tmax=33.0, tmin=21.0, wind=7.0, sm=0.09, et0=5.2),
        settings=s,
        lang="en",
        fetched_at=now.isoformat(),
        cached=False,
        cache_age_seconds=0.0,
        now_dt=now,
    )
    assert "irrigate" in [a.key for a in acts_irr]

    # 5. Done / active Snooze / Dismiss hide actions; expired Snooze reappears
    states = [
        FieldActionStateOut(
            field_id="fld_1",
            action_key="irrigate",
            status="done",
            snooze_until=None,
            updated_at=now.isoformat(),
        ),
        FieldActionStateOut(
            field_id="fld_1",
            action_key="spray_window_ok",
            status="snoozed",
            snooze_until=(now + timedelta(hours=12)).isoformat(),
            updated_at=now.isoformat(),
        ),
        FieldActionStateOut(
            field_id="fld_1",
            action_key="field_work_window",
            status="snoozed",
            snooze_until=(now - timedelta(hours=2)).isoformat(),
            updated_at=now.isoformat(),
        ),
    ]
    acts_f = evaluate_today_actions(
        stage="vegetative",
        today_day=_day(rain=0.0, tmax=33.0, tmin=21.0, wind=7.0, sm=0.09, et0=5.2),
        settings=s,
        lang="en",
        fetched_at=now.isoformat(),
        cached=False,
        cache_age_seconds=0.0,
        action_states=states,
        now_dt=now,
    )
    assert [a.key for a in acts_f] == ["field_work_window"]


def test_storage_and_api_field_today_endpoints(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "test_today.db"
    cfg = Settings(DB_PATH=str(db_file))
    storage = SQLiteStorageAdapter(cfg)

    created = storage.save_field(
        SavedFieldCreate(
            anonymous_id="anon_test_1234",
            field_label="North Plot",
            soil=SoilType.RED,
            season=Season.KHARIF,
            rain=RainLevel.MEDIUM,
            water=WaterSource.RAINFED,
            crop_id="ragi",
            lat=12.97,
            lon=77.59,
            sowing_date="2026-11-01",
        )
    )
    assert created.stage_override is None

    # Update stage override
    updated = storage.update_field_stage(created.id, FieldStageUpdate(stage_override="flowering"))
    assert updated is not None and updated.stage_override == "flowering"

    # Persist action state
    st = storage.upsert_action_state(
        created.id, FieldActionStateRequest(action_key="irrigate", status="done")
    )
    assert st.status == "done"

    # Record past-season memory
    hist = storage.record_field_history(
        created.id,
        FieldSeasonHistoryCreate(
            anonymous_id="anon_test_1234",
            crop_id="ragi",
            season=Season.KHARIF,
            sowing_date="2026-06-15",
            harvest_date="2026-10-10",
            outcome_rating="good",
            notes_short="Steady rain",
        ),
    )
    assert hist.outcome_rating == "good"
    assert len(storage.list_field_history(created.id)) == 1

    # API test: 404 on unknown field + forecast unavailable graceful response
    app = create_app(cfg)
    with TestClient(app) as client:
        # CORS preflight must permit PATCH for stage overrides
        pre = client.options(
            f"/v1/field/{created.id}/stage",
            headers={
                "Origin": "http://localhost:4173",
                "Access-Control-Request-Method": "PATCH",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert pre.status_code == 200
        assert "PATCH" in pre.headers.get("access-control-allow-methods", "")

        assert client.get("/v1/field/fld_missing/today").status_code == 404

        async def _fake_get_weather(*args, **kwargs):
            from fastapi import HTTPException

            raise HTTPException(status_code=503, detail="down")

        import app.services.field_today as ft_mod

        monkeypatch.setattr(ft_mod, "get_weather", _fake_get_weather)
        r = client.get(f"/v1/field/{created.id}/today", params={"lang": "kn"})
        assert r.status_code == 200
        body = r.json()
        assert body["forecast_status"] == "unavailable"
        assert body["actions"] == []
        assert body["stage"] == "flowering"
        assert body["stage_source"] == "farmer_override"
        assert len(body["past_seasons"]) == 1
        assert body["push_digest_enabled"] is False
