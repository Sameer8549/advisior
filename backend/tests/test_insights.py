"""Unit tests for /v1/insights statistics, partial degradation, caching, licences, and Ask get_trends."""

from __future__ import annotations

import json
import math
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers.openmeteo import OpenMeteoArchiveData
from app.schemas import CropRainfallNeed, Season, YieldYearPoint
from app.services.insights import (
    compute_monthly_rainfall,
    compute_percentile,
    compute_seasonal_rain_and_dry_spells,
    compute_spearman_rho,
    compute_yield_statistics,
    normalize_district_name,
    normalize_state_name,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_compute_percentile_hand_verified() -> None:
    vals = [100.0, 200.0, 300.0, 400.0, 500.0]
    assert compute_percentile(vals, 0.10) == 140.0
    assert compute_percentile(vals, 0.25) == 200.0
    assert compute_percentile(vals, 0.50) == 300.0
    assert compute_percentile(vals, 0.75) == 400.0
    assert compute_percentile(vals, 0.90) == 460.0


def test_seasonal_rain_and_dry_spells_hand_verified() -> None:
    # Kharif = months 6..10. Craft two seasons with exact dry runs and boundary 2.5 mm.
    times: list[str] = []
    precips: list[float] = []
    # 2020 June 1..10: 5 dry (<2.5), day 6 = 2.5 (breaks!), days 7..10 = 10.0 each
    for day in range(1, 11):
        times.append(f"2020-06-{day:02d}")
    precips.extend([0.0, 1.0, 2.49, 0.0, 0.0, 2.5, 10.0, 10.0, 10.0, 10.0])

    # 2021 June 1..12: total = 1200 mm -> excess over [500, 900]; dry run = 2 days (<2.5)
    for day in range(1, 13):
        times.append(f"2021-06-{day:02d}")
    precips.extend([0.0, 1.5] + [120.0] * 10)

    arch = OpenMeteoArchiveData(
        latitude=13.0,
        longitude=77.6,
        timezone="Asia/Kolkata",
        daily={"time": times, "precipitation_sum": precips},
    )
    rain_pts, dry_pts = compute_seasonal_rain_and_dry_spells(
        arch,
        season=Season.KHARIF,
        start_year=2020,
        end_year=2021,
        dry_threshold_mm=2.5,
        rain_min_mm=500.0,
        rain_max_mm=900.0,
        dry_tolerance_days=4,
    )
    assert len(rain_pts) == 2
    assert rain_pts[0].year == 2020
    assert rain_pts[0].total_mm == 46.0  # sum = 3.49 + 2.5 + 40 = 45.99 -> 46.0
    assert rain_pts[0].adequacy == "short"
    assert rain_pts[1].year == 2021
    assert rain_pts[1].total_mm == 1201.5
    assert rain_pts[1].adequacy == "excess"

    assert dry_pts[0].max_consecutive_dry_days == 5
    assert dry_pts[0].exceeded_tolerance is True  # 5 > 4
    assert dry_pts[1].max_consecutive_dry_days == 2
    assert dry_pts[1].exceeded_tolerance is False


def test_rabi_cross_year_grouping_and_hand_spearman_yield_stats() -> None:
    # Rabi (Nov-Mar): 2020-11-01 + 2021-01-01 belong to cycle_year 2020
    arch = OpenMeteoArchiveData(
        latitude=15.8,
        longitude=74.5,
        timezone="Asia/Kolkata",
        daily={
            "time": ["2020-11-15", "2021-01-10"],
            "precipitation_sum": [30.0, 20.0],
        },
    )
    rain_pts, _ = compute_seasonal_rain_and_dry_spells(
        arch,
        season=Season.RABI,
        start_year=2020,
        end_year=2021,
    )
    assert len(rain_pts) == 1
    assert rain_pts[0].year == 2020
    assert rain_pts[0].total_mm == 50.0

    # Hand-computed 10-year linear yield series: 1000, 1100, ..., 1900 (mean=1450, slope=100/yr)
    series = [
        YieldYearPoint(
            year=2000 + i, area_ha=100.0, production_tonnes=100.0 + i * 10.0, yield_kg_ha=1000.0 + i * 100.0
        )
        for i in range(10)
    ]
    rain_perfect = {2000 + i: 400.0 + i * 20.0 for i in range(10)}
    stats = compute_yield_statistics(series, rain_perfect)
    assert stats["latest_year"].year == 2009
    assert stats["latest_year"].yield_kg_ha == 1900.0
    assert stats["moving_avg_5y_kg_ha"] == 1700.0  # mean(1500,1600,1700,1800,1900)
    assert stats["linear_trend_pct_per_year"] == round((100.0 / 1450.0) * 100.0, 2)  # 6.9
    expected_sd = math.sqrt(sum((y - 1450.0) ** 2 for y in [1000.0 + i * 100.0 for i in range(10)]) / 9.0)
    assert stats["variability_cv_pct"] == round((expected_sd / 1450.0) * 100.0, 2)
    assert stats["best_year"].year == 2009
    assert stats["worst_year"].year == 2000
    assert stats["spearman_vs_rain"].n == 10
    assert stats["spearman_vs_rain"].rho == 1.0
    assert stats["spearman_vs_rain"].label == "association, not cause"

    # With n < 10 overlapping years, rho MUST be None
    rain_9 = {2000 + i: 400.0 + i * 20.0 for i in range(9)}
    stats_9 = compute_yield_statistics(series, rain_9)
    assert stats_9["spearman_vs_rain"].n == 9
    assert stats_9["spearman_vs_rain"].rho is None
    assert stats_9["spearman_vs_rain"].label == "association, not cause"

    # Tie-aware Spearman check
    assert compute_spearman_rho([1.0, 2.0, 2.0, 4.0], [10.0, 20.0, 20.0, 40.0]) == 1.0
    assert compute_spearman_rho([1.0, 2.0, 3.0, 4.0], [40.0, 30.0, 20.0, 10.0]) == -1.0


def test_district_normalization_and_fallback_order(tmp_path: Path) -> None:
    assert normalize_district_name("Belgaum") == "BELAGAVI"
    assert normalize_district_name("Gulbarga") == "KALABURAGI"
    assert normalize_district_name("Bengaluru") == "BENGALURU URBAN"
    assert normalize_district_name("Mangaluru") == "DAKSHINA KANNADA"
    assert normalize_state_name("Orissa") == "ODISHA"

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "down"})

    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "ins.db")),
        provider_transport=httpx.MockTransport(handler),
    )
    with TestClient(app) as client:
        # 1. Renamed Karnataka district matches exact district level
        r_dist = client.get(
            "/v1/insights",
            params={"crop_id": "jowar", "state": "Karnataka", "district": "Belgaum", "season": "kharif"},
        )
        assert r_dist.status_code == 200
        d1 = r_dist.json()
        assert d1["yield"]["status"] == "ok"
        assert d1["yield"]["scope"] == "district"
        assert d1["yield"]["normalized_district"] == "BELAGAVI"

        # 2. Unknown district in Karnataka falls back to state aggregate cleanly
        r_state = client.get(
            "/v1/insights",
            params={
                "crop_id": "jowar",
                "state": "Karnataka",
                "district": "Imaginary Taluk",
                "season": "kharif",
            },
        )
        assert r_state.status_code == 200
        d2 = r_state.json()
        assert d2["yield"]["status"] == "ok"
        assert d2["yield"]["scope"] == "state"
        assert "state aggregate" in d2["yield"]["fallback_reason"]

        # 3. State with zero data returns honest empty state (never fabricated)
        r_none = client.get(
            "/v1/insights",
            params={
                "crop_id": "jowar",
                "state": "NowhereState",
                "district": "NowhereDist",
                "season": "kharif",
            },
        )
        assert r_none.status_code == 200
        d3 = r_none.json()
        assert d3["yield"]["status"] == "empty"
        assert d3["yield"]["scope"] == "none"
        assert d3["yield"]["series"] == []
        assert "No official" in d3["yield"]["detail"]


def test_partial_rendering_caching_latency_and_soil_test_post(tmp_path: Path) -> None:
    archive_calls = 0

    def build_mock_archive_days() -> dict[str, list]:
        dates = []
        precips = []
        for yr in range(1996, 2026):
            for m in (6, 7, 8, 9, 10):
                for d in range(1, 29):
                    dates.append(f"{yr}-{m:02d}-{d:02d}")
                    precips.append(5.0 if d % 3 == 0 else 0.5)
        return {"time": dates, "precipitation_sum": precips}

    arch_daily = build_mock_archive_days()

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal archive_calls
        url = str(req.url)
        if "/archive" in url:
            archive_calls += 1
            return httpx.Response(
                200,
                json={"latitude": 13.0, "longitude": 77.6, "timezone": "Asia/Kolkata", "daily": arch_daily},
            )
        if "/forecast" in url:
            return httpx.Response(
                200,
                json={
                    "latitude": 12.97,
                    "longitude": 77.59,
                    "timezone": "Asia/Kolkata",
                    "current": {
                        "soil_moisture_0_to_1cm": 0.21,
                        "soil_moisture_1_to_3cm": 0.22,
                        "soil_moisture_3_to_9cm": 0.24,
                        "soil_moisture_9_to_27cm": 0.27,
                        "soil_moisture_27_to_81cm": 0.30,
                        "soil_temperature_0cm": 24.5,
                        "soil_temperature_6cm": 24.0,
                        "soil_temperature_18cm": 23.5,
                        "soil_temperature_54cm": 23.0,
                    },
                    "daily": {"time": ["2026-12-14"], "precipitation_sum": [0.0]},
                    "hourly": {
                        "time": ["2026-12-14T00:00", "2026-12-14T01:00"],
                        "soil_moisture_0_to_1cm": [0.20, 0.22],
                        "soil_moisture_1_to_3cm": [0.21, 0.23],
                        "soil_moisture_3_to_9cm": [0.23, 0.25],
                        "soil_moisture_9_to_27cm": [0.26, 0.28],
                        "soil_moisture_27_to_81cm": [0.29, 0.31],
                        "soil_temperature_0cm": [24.0, 25.0],
                        "soil_temperature_6cm": [23.8, 24.2],
                        "soil_temperature_18cm": [23.4, 23.6],
                        "soil_temperature_54cm": [23.0, 23.0],
                    },
                },
            )
        # Simulate Agmarknet unavailable while other blocks work
        return httpx.Response(503, json={"error": "agmarknet down"})

    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "warm.db"), DATA_GOV_IN_API_KEY="test-key"),
        provider_transport=httpx.MockTransport(handler),
    )
    with TestClient(app) as client:
        # Cold POST call with optional soil_test
        r1 = client.post(
            "/v1/insights",
            json={
                "crop_id": "ragi",
                "lat": 12.9716,
                "lon": 77.5946,
                "state": "Karnataka",
                "district": "Bengaluru Rural",
                "season": "kharif",
                "soil": "red",
                "soil_test": {"ph": 6.2, "ec": 0.5, "n_rating": "medium"},
                "locale": "en",
            },
        )
        assert r1.status_code == 200
        body = r1.json()
        assert body["rain_history"]["status"] == "ok"
        assert body["rain_history"]["years_total"] == 30
        assert body["dry_spells"]["status"] == "ok"
        assert body["yield"]["status"] == "ok"
        assert body["yield"]["spearman_vs_rain"]["label"] == "association, not cause"
        assert body["price"]["forecast_supported"] is False
        assert body["price"]["status"] == "partial"
        assert len(body["price"]["msp_history"]) >= 7
        assert body["soil_profile"]["typical_label"] == "typical"
        assert len(body["soil_profile"]["moisture_layers"]) == 5
        assert len(body["soil_profile"]["temperature_layers"]) == 4
        assert body["soil_profile"]["soil_test_summary"]["ph"] == 6.2
        # 30-year precipitation (1 call) + recent 2-year temperature (1 call) = 2 archive calls
        assert archive_calls == 2

        # Verify provenance carries CC BY 4.0, GODL-India, and never exposes internal filenames
        licences = " ".join(p["licence"] for p in body["provenance"])
        assert "CC BY 4.0" in licences
        assert "GODL-India" in licences
        prov_dump = json.dumps(body["provenance"])
        for forbidden in (".json", ".db", ".py", "crops.json", "soil_profiles.json"):
            assert forbidden not in prov_dump

        # Warm call at slightly shifted coord within same 0.1-deg cell (12.98, 77.61 -> 13.0, 77.6)
        r2 = client.get(
            "/v1/insights",
            params={
                "crop_id": "ragi",
                "lat": 12.98,
                "lon": 77.61,
                "state": "Karnataka",
                "district": "Bengaluru Rural",
                "season": "kharif",
                "soil": "red",
            },
        )
        assert r2.status_code == 200
        body2 = r2.json()
        # 30-year precipitation (1 call) + recent 2-year temperature (1 call) = 2 archive calls
        assert archive_calls == 2  # Zero extra Open-Meteo archive hits due to 0.1-deg cache
        assert body2["rain_history"]["cached"] is True
        assert body2["latency_ms"] < 1500.0


def test_licences_and_data_sources_docs_exist_and_ask_trends_tool_enabled(tmp_path: Path) -> None:
    lic = (REPO_ROOT / "docs" / "LICENSES.md").read_text(encoding="utf-8")
    ds = (REPO_ROOT / "docs" / "DATA_SOURCES.md").read_text(encoding="utf-8")
    assert "CC BY 4.0" in lic
    assert "non-commercial" in lic.lower()
    assert "GODL-India" in lic
    assert "ICRISAT" in lic
    assert "35be999b-0208-4354-b557-f6ca9a5355de" in ds
    assert "ingest_yield.py" in ds

    # Confirm CropRainfallNeed defaults & enabled trends tool in default Settings
    cfg = Settings(_env_file=None, DB_PATH=str(tmp_path / "ask.db"))
    assert cfg.ENABLE_TRENDS_TOOL is True
    _ = CropRainfallNeed(min_mm=400, max_mm=750)


def test_monthly_rainfall_aggregation() -> None:
    arch = OpenMeteoArchiveData(
        latitude=12.9,
        longitude=77.6,
        timezone="Asia/Kolkata",
        daily={
            "time": [
                "2021-01-05",
                "2021-07-02",
                "2021-07-03",
                "2022-07-10",
                "2022-10-12",
            ],
            "precipitation_sum": [2.0, 50.0, 70.0, 80.0, 40.0],
        },
    )
    monthly = compute_monthly_rainfall(arch, start_year=2021, end_year=2022)
    assert len(monthly) == 12
    jan = monthly[0]
    jul = monthly[6]
    oct_m = monthly[9]
    assert jan.month == 1 and jan.mean_mm == 2.0 and jan.wet_years == 0
    # July: 2021 total = 120.0, 2022 total = 80.0 => mean = 100.0, 2 wet years
    assert jul.month == 7
    assert jul.mean_mm == 100.0
    assert jul.total_years == 2
    assert jul.wet_years == 2
    assert [pt.total_mm for pt in jul.years] == [120.0, 80.0]
    assert oct_m.month == 10 and oct_m.mean_mm == 40.0 and oct_m.wet_years == 1
