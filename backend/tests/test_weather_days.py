"""Unit tests for weather forecast caching, 7-year seasonal outlook, and every day rule."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas import DailyWeatherSummary, HourlyWeatherPoint, Season
from app.services.weather import evaluate_day_rules


def _build_forecast_payload(days: int = 7) -> dict:
    base_date = datetime(2026, 7, 1, tzinfo=UTC)
    d_dates: list[str] = []
    tmax: list[float] = []
    tmin: list[float] = []
    psum: list[float] = []
    pprob: list[float] = []
    wmax: list[float] = []
    et0_d: list[float] = []

    h_time: list[str] = []
    h_p: list[float] = []
    h_t: list[float] = []
    h_w: list[float] = []
    h_sm0: list[float] = []
    h_sm1: list[float] = []
    h_et0: list[float] = []

    for i in range(days):
        cur = base_date + timedelta(days=i)
        d_dates.append(cur.strftime("%Y-%m-%d"))
        tmax.append(31.0 + i)
        tmin.append(22.0)
        psum.append(0.5 if i == 0 else 4.0)
        pprob.append(20 if i == 0 else 65)
        wmax.append(10.0)
        et0_d.append(4.8)
        for hr in range(24):
            t_str = (cur + timedelta(hours=hr)).strftime("%Y-%m-%dT%H:00")
            h_time.append(t_str)
            h_p.append(2.0 if (i == 0 and hr == 23) else 0.0)
            h_t.append(27.0)
            h_w.append(9.0)
            h_sm0.append(0.24)
            h_sm1.append(0.25)
            h_et0.append(0.2)

    return {
        "latitude": 12.97,
        "longitude": 77.59,
        "timezone": "Asia/Kolkata",
        "daily": {
            "time": d_dates,
            "temperature_2m_max": tmax,
            "temperature_2m_min": tmin,
            "precipitation_sum": psum,
            "precipitation_probability_max": pprob,
            "wind_speed_10m_max": wmax,
            "et0_fao_evapotranspiration_sum": et0_d,
        },
        "hourly": {
            "time": h_time,
            "precipitation": h_p,
            "temperature_2m": h_t,
            "wind_speed_10m": h_w,
            "soil_moisture_0_to_1cm": h_sm0,
            "soil_moisture_1_to_3cm": h_sm1,
            "et0_fao_evapotranspiration": h_et0,
        },
    }


def _build_archive_payload() -> dict:
    # 7 full years 2019-2025:
    # Kharif months (Jun-Oct) -> 100mm * 5 = 500mm ("medium")
    # Rabi months (Nov-Mar) -> 30mm * 5 = 150mm ("low")
    # Zaid months (Mar-Jun) -> 220mm * 4 = 880mm ("high")
    times: list[str] = []
    precips: list[float] = []
    et0s: list[float] = []
    d = datetime(2019, 1, 1, tzinfo=UTC)
    end = datetime(2025, 12, 31, tzinfo=UTC)
    while d <= end:
        times.append(d.strftime("%Y-%m-%d"))
        if d.day == 15:
            if d.month in (6, 7, 8, 9, 10):
                precips.append(100.0 if d.month != 6 else 220.0)
            elif d.month in (3, 4, 5):
                precips.append(220.0 if d.month != 3 else 30.0)
            else:
                precips.append(30.0)
        else:
            precips.append(0.0)
        et0s.append(4.0)
        d += timedelta(days=1)

    return {
        "latitude": 12.97,
        "longitude": 77.59,
        "timezone": "Asia/Kolkata",
        "daily": {"time": times, "precipitation_sum": precips, "et0_fao_evapotranspiration_sum": et0s},
    }


def test_weather_and_outlook_caching_and_buckets(tmp_path: Path) -> None:
    calls = {"forecast": 0, "archive": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if "archive" in str(req.url):
            calls["archive"] += 1
            return httpx.Response(200, json=_build_archive_payload())
        if "/forecast" in req.url.path:
            calls["forecast"] += 1
            return httpx.Response(200, json=_build_forecast_payload())
        return httpx.Response(404)

    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "w.db")),
        provider_transport=httpx.MockTransport(handler),
    )
    with TestClient(app) as client:
        r1 = client.get("/v1/weather", params={"lat": 12.9716, "lon": 77.5946})
        assert r1.status_code == 200
        b1 = r1.json()
        assert b1["status"] == "ok"
        assert b1["cached"] is False
        assert b1["source"] == "Open-Meteo"
        assert len(b1["daily"]) == 7
        assert len(b1["hourly"]) == 168

        # Nearby coordinate within rounded 0.01 hits 15-minute cache
        r2 = client.get("/v1/weather", params={"lat": 12.9722, "lon": 77.5912})
        assert r2.status_code == 200
        b2 = r2.json()
        assert b2["cached"] is True
        assert calls["forecast"] == 1

        # Outlook across all 3 seasons uses 1 archive call cached by rounded coord
        rk = client.get("/v1/outlook", params={"lat": 12.9716, "lon": 77.5946, "season": "kharif"})
        rr = client.get("/v1/outlook", params={"lat": 12.972, "lon": 77.594, "season": "rabi"})
        rz = client.get("/v1/outlook", params={"lat": 12.971, "lon": 77.594, "season": "zaid"})
        assert rk.status_code == 200 and rr.status_code == 200 and rz.status_code == 200
        assert calls["archive"] == 1
        assert rk.json()["cached"] is False
        assert rr.json()["cached"] is True
        assert rr.json()["rain_level"] == "low"
        assert rk.json()["rain_level"] == "medium"
        assert rz.json()["rain_level"] == "medium"  # (30 + 220 + 220 + 220) = 690mm -> medium


def test_weather_unavailable_state_on_upstream_error(tmp_path: Path) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="service unavailable")

    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "w2.db"), PROVIDER_TIMEOUT_SECONDS=1.0),
        provider_transport=httpx.MockTransport(handler),
    )
    with TestClient(app) as client:
        rw = client.get("/v1/weather", params={"lat": 12.97, "lon": 77.59})
        assert rw.status_code == 200
        assert rw.json()["status"] == "unavailable"
        assert rw.json()["daily"] == []

        rd = client.get("/v1/advisor/days", params={"lat": 12.97, "lon": 77.59, "locale": "kn"})
        assert rd.status_code == 200
        assert rd.json()["status"] == "unavailable"
        assert rd.json()["thresholds_verification"] == "TODO-VERIFY"


def _hourly_rain_at(day_str: str, offset_hours: int, rain_mm: float) -> list[HourlyWeatherPoint]:
    base = datetime.fromisoformat(f"{day_str}T06:00:00")
    pts: list[HourlyWeatherPoint] = []
    for hr in range(24):
        pts.append(
            HourlyWeatherPoint(
                time=(base + timedelta(hours=hr)).strftime("%Y-%m-%dT%H:00"),
                precipitation_mm=rain_mm if hr == offset_hours else 0.0,
            )
        )
    return pts


def test_every_day_rule_and_alerts() -> None:
    s = Settings(_env_file=None)

    # 1. Good day across all 4 actions
    d_good = DailyWeatherSummary(
        date="2026-07-01",
        precipitation_sum_mm=0.0,
        temp_max_c=30.0,
        wind_speed_max_kmh=8.0,
        soil_moisture_mean=0.22,
        et0_sum_mm=5.0,
    )
    res_good = evaluate_day_rules(d_good, hourly=[], locale="en", settings=s)
    statuses_good = {a.action: a.status for a in res_good.activities}
    assert statuses_good == {"sowing": "good", "irrigation": "good", "spraying": "good", "harvest": "good"}
    assert res_good.alerts == []

    # 2. Rain expected in 18 hours -> wait to spray + wait to harvest
    d_rain18 = DailyWeatherSummary(
        date="2026-07-02",
        precipitation_sum_mm=0.0,
        temp_max_c=29.0,
        wind_speed_max_kmh=8.0,
        soil_moisture_mean=0.24,
        et0_sum_mm=4.0,
    )
    res_18 = evaluate_day_rules(
        d_rain18,
        hourly=_hourly_rain_at("2026-07-02", 18, 3.5),
        locale="en",
        settings=s,
    )
    acts_18 = {a.action: a for a in res_18.activities}
    assert acts_18["spraying"].status == "wait"
    assert acts_18["spraying"].reason_key == "spray_wait_rain"
    assert "18" in acts_18["spraying"].reason
    assert acts_18["harvest"].status == "wait"

    # 3. Heavy rain + heat + strong wind -> avoid + all 3 alerts
    d_extreme = DailyWeatherSummary(
        date="2026-07-03",
        precipitation_sum_mm=45.0,
        temp_max_c=41.0,
        wind_speed_max_kmh=36.0,
        soil_moisture_mean=0.45,
        et0_sum_mm=6.0,
    )
    res_ext = evaluate_day_rules(d_extreme, hourly=[], locale="hi", settings=s)
    acts_ext = {a.action: a.status for a in res_ext.activities}
    assert acts_ext == {"sowing": "avoid", "irrigation": "avoid", "spraying": "avoid", "harvest": "avoid"}
    alert_codes = {al.code for al in res_ext.alerts}
    assert alert_codes == {"heavy_rain", "heat", "strong_wind"}

    # 4. Dry soil waits to sow; windy day waits to spray; wet soil (26mm) waits to sow
    d_dry = DailyWeatherSummary(
        date="2026-07-04",
        precipitation_sum_mm=0.0,
        temp_max_c=33.0,
        wind_speed_max_kmh=18.0,
        soil_moisture_mean=0.08,
        et0_sum_mm=5.5,
    )
    res_dry = evaluate_day_rules(d_dry, hourly=[], locale="te", settings=s)
    acts_dry = {a.action: a for a in res_dry.activities}
    assert acts_dry["sowing"].reason_key == "sow_wait_dry"
    assert acts_dry["spraying"].reason_key == "spray_wait_wind"

    d_wet = DailyWeatherSummary(
        date="2026-07-05",
        precipitation_sum_mm=26.0,
        temp_max_c=27.0,
        wind_speed_max_kmh=10.0,
        soil_moisture_mean=0.30,
        et0_sum_mm=2.0,
    )
    res_wet = evaluate_day_rules(d_wet, hourly=[], locale="ta", settings=s)
    acts_wet = {a.action: a for a in res_wet.activities}
    assert acts_wet["sowing"].reason_key == "sow_wait_wet"
    assert acts_wet["irrigation"].reason_key == "irrigate_wait_rain"

    # Also verify Season enum accepts all 3 seasons
    assert Season.KHARIF and Season.RABI and Season.ZAID
