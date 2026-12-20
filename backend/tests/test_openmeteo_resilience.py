"""Unit tests for Open-Meteo archive/forecast isolation, 429 handling, single-flight, and deadlines."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.providers.registry import ProviderRegistry
from app.schemas import InsightsRequest, Season, SoilType
from app.services.insights import _ARCHIVE_INFLIGHT
from app.services.insights import get_insights as compute_insights


def _sample_archive_json(lat: float = 12.9, lon: float = 77.6) -> dict:
    return {
        "latitude": lat,
        "longitude": lon,
        "timezone": "Asia/Kolkata",
        "daily": {
            "time": ["2024-06-01", "2024-06-02", "2025-06-01", "2025-06-02"],
            "precipitation_sum": [12.0, 8.0, 15.0, 5.0],
        },
    }


def _sample_forecast_json(lat: float = 12.9, lon: float = 77.6) -> dict:
    return {
        "latitude": lat,
        "longitude": lon,
        "timezone": "Asia/Kolkata",
        "current": {"temperature_2m": 28.0},
        "daily": {
            "time": ["2026-12-19"],
            "temperature_2m_max": [30.0],
            "temperature_2m_min": [18.0],
            "precipitation_sum": [0.0],
        },
        "hourly": {"time": ["2026-12-19T00:00"], "precipitation": [0.0]},
    }


@pytest.mark.asyncio
async def test_archive_429_burst_keeps_forecast_working_and_breaker_closed(tmp_path: Path) -> None:
    _ARCHIVE_INFLIGHT.clear()
    archive_hits = 0
    forecast_hits = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal archive_hits, forecast_hits
        url = str(request.url)
        if "/archive" in url:
            archive_hits += 1
            return httpx.Response(
                429,
                headers={"Retry-After": "12"},
                json={"error": True, "reason": "Minutely API request limit exceeded"},
            )
        if "/forecast" in url:
            forecast_hits += 1
            return httpx.Response(200, json=_sample_forecast_json())
        return httpx.Response(404)

    settings = Settings(_env_file=None, DB_PATH=str(tmp_path / "om.db"))
    registry = ProviderRegistry(settings, transport=httpx.MockTransport(handler))
    cache: dict = {}

    try:
        # Fire 8 cold distinct points hitting 429 on archive
        for i in range(8):
            t0 = time.monotonic()
            res = await compute_insights(
                InsightsRequest(
                    crop_id="jowar",
                    lat=12.0 + i * 0.3,
                    lon=75.0 + i * 0.3,
                    state="Karnataka",
                    district="Belagavi",
                    season=Season.KHARIF,
                    soil=SoilType.BLACK,
                ),
                registry=registry,
                settings=settings,
                cache=cache,
            )
            elapsed = time.monotonic() - t0
            assert elapsed < 20.0
            assert res.rain_history.status == "rate_limited"
            assert res.rain_history.retry_after_seconds is not None
            assert res.rain_history.retry_after_seconds >= 10

        # Forecast MUST still work and archive breaker MUST remain CLOSED (429 != failure)
        assert registry.open_meteo.archive.breaker.state == "closed"
        assert registry.open_meteo.breaker.state == "closed"
        fc = await registry.open_meteo.forecast(12.97, 77.59)
        assert fc.data.current["temperature_2m"] == 28.0
        assert forecast_hits >= 1

        # Negative cache prevents hammering the same rate-limited cell again immediately
        hits_before = archive_hits
        again = await compute_insights(
            InsightsRequest(
                crop_id="jowar",
                lat=12.0,
                lon=75.0,
                state="Karnataka",
                district="Belagavi",
                season=Season.KHARIF,
                soil=SoilType.BLACK,
            ),
            registry=registry,
            settings=settings,
            cache=cache,
        )
        assert again.rain_history.status == "rate_limited"
        assert archive_hits == hits_before
    finally:
        await registry.aclose()


@pytest.mark.asyncio
async def test_archive_single_flight_deduplicates_concurrent_cold_requests(tmp_path: Path) -> None:
    _ARCHIVE_INFLIGHT.clear()
    precip_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal precip_calls
        url = str(request.url)
        if "/archive" in url:
            if "precipitation_sum" in url:
                precip_calls += 1
                await asyncio.sleep(0.15)
            return httpx.Response(200, json=_sample_archive_json())
        if "/forecast" in url:
            return httpx.Response(200, json=_sample_forecast_json())
        return httpx.Response(404)

    settings = Settings(_env_file=None, DB_PATH=str(tmp_path / "sf.db"))
    registry = ProviderRegistry(settings, transport=httpx.MockTransport(handler))
    cache: dict = {}

    try:
        req = InsightsRequest(
            crop_id="ragi",
            lat=13.12,
            lon=77.41,
            state="Karnataka",
            district="Bengaluru Rural",
            season=Season.KHARIF,
            soil=SoilType.RED,
        )
        results = await asyncio.gather(
            compute_insights(req, registry=registry, settings=settings, cache=cache),
            compute_insights(req, registry=registry, settings=settings, cache=cache),
            compute_insights(req, registry=registry, settings=settings, cache=cache),
        )
        assert len(results) == 3
        assert all(r.rain_history.status in {"ok", "empty"} for r in results)
        # Single-flight collapsed all 3 concurrent cold requests into 1 precip call
        assert precip_calls == 1
    finally:
        await registry.aclose()


@pytest.mark.asyncio
async def test_archive_breaker_recovers_after_cooldown_without_touching_forecast(
    tmp_path: Path,
) -> None:
    fail_archive = True

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "/archive" in url:
            if fail_archive:
                return httpx.Response(503, text=json.dumps({"error": "down"}))
            return httpx.Response(200, json=_sample_archive_json())
        if "/forecast" in url:
            return httpx.Response(200, json=_sample_forecast_json())
        return httpx.Response(404)

    settings = Settings(_env_file=None, DB_PATH=str(tmp_path / "cb.db"))
    registry = ProviderRegistry(settings, transport=httpx.MockTransport(handler))
    registry.open_meteo.archive.breaker.failure_threshold = 2
    registry.open_meteo.archive.breaker.recovery_timeout_s = 0.2
    try:
        for _ in range(2):
            with pytest.raises(Exception):  # noqa: B017
                await registry.open_meteo.archive_daily(
                    12.9, 77.6, start_date="2024-01-01", end_date="2024-12-31", daily="precipitation_sum"
                )
        assert registry.open_meteo.archive.breaker.state == "open"
        # Forecast remains completely unaffected
        assert registry.open_meteo.breaker.state == "closed"
        fc = await registry.open_meteo.forecast(12.9, 77.6)
        assert fc.data.current["temperature_2m"] == 28.0

        # Wait past recovery cooldown -> half_open -> succeeds -> closed
        fail_archive = False
        await asyncio.sleep(0.25)
        ok = await registry.open_meteo.archive_daily(
            12.9, 77.6, start_date="2024-01-01", end_date="2024-12-31", daily="precipitation_sum"
        )
        assert ok.data.latitude == 12.9
        assert registry.open_meteo.archive.breaker.state == "closed"
    finally:
        await registry.aclose()
