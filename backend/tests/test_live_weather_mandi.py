"""Live tests across 8 Karnataka points x 3 seasons (weather & outlook) and real Agmarknet mandi queries."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app

KARNATAKA_POINTS: list[tuple[str, float, float]] = [
    ("Bengaluru", 12.9716, 77.5946),
    ("Mysuru", 12.2958, 76.6394),
    ("Belagavi", 15.8497, 74.4977),
    ("Kalaburagi", 17.3297, 76.8343),
    ("Mangaluru", 12.9141, 74.8560),
    ("Shivamogga", 13.9299, 75.5681),
    ("Hassan", 13.0033, 76.1004),
    ("Raichur", 16.2120, 77.3439),
]


@pytest.mark.live
@pytest.mark.parametrize(("city", "lat", "lon"), KARNATAKA_POINTS)
def test_live_karnataka_weather_outlook_all_three_seasons(city: str, lat: float, lon: float) -> None:
    settings = get_settings()
    if settings.LIVE_TEST_BUDGET_OPEN_METEO < 20:
        pytest.skip("LIVE_TEST_BUDGET_OPEN_METEO < 20 required for 8 Karnataka points")

    app = create_app(Settings())
    with TestClient(app) as client:
        rw = client.get("/v1/weather", params={"lat": lat, "lon": lon})
        assert rw.status_code == 200
        wb = rw.json()
        assert wb["status"] == "ok", f"{city} weather failed: {wb.get('detail')}"
        assert len(wb["daily"]) == 7
        assert len(wb["hourly"]) >= 24 * 7

        rd = client.get("/v1/advisor/days", params={"lat": lat, "lon": lon, "crop": "ragi", "locale": "kn"})
        assert rd.status_code == 200
        assert rd.json()["status"] == "ok"
        assert len(rd.json()["days"]) == 7

        for season in ("kharif", "rabi", "zaid"):
            ro = client.get("/v1/outlook", params={"lat": lat, "lon": lon, "season": season})
            assert ro.status_code == 200
            ob = ro.json()
            assert ob["status"] == "ok", f"{city}/{season} outlook failed: {ob.get('detail')}"
            assert ob["rain_level"] in {"low", "medium", "high"}
            assert ob["years_sampled"] >= 5


@pytest.mark.live
def test_live_agmarknet_crops_districts_and_empty_state() -> None:
    settings = get_settings()
    if not settings.DATA_GOV_IN_API_KEY.strip():
        pytest.skip("DATA_GOV_IN_API_KEY missing in backend/.env")
    if settings.LIVE_TEST_BUDGET_DATA_GOV_IN < 6:
        pytest.skip("LIVE_TEST_BUDGET_DATA_GOV_IN < 6")

    app = create_app(settings)
    with TestClient(app) as client:
        # Real queries across several crops & Karnataka districts
        r_rice = client.get(
            "/v1/mandi/prices",
            params={"state": "Karnataka", "commodity": "rice", "lat": 12.9716, "lon": 77.5946},
        )
        assert r_rice.status_code == 200
        assert r_rice.json()["status"] in {"ok", "empty"}
        assert r_rice.json()["msp"]["crop_id"] == "rice"
        assert r_rice.json()["historical_supported"] is False

        r_tur = client.get(
            "/v1/mandi/prices",
            params={"state": "Karnataka", "district": "Kalaburagi", "commodity": "tur"},
        )
        assert r_tur.status_code == 200
        assert r_tur.json()["status"] in {"ok", "empty"}
        assert r_tur.json()["msp"]["crop_id"] == "tur"

        r_maize = client.get(
            "/v1/mandi/prices",
            params={"state": "Karnataka", "commodity": "maize", "lat": 16.212, "lon": 77.3439},
        )
        assert r_maize.status_code == 200
        assert r_maize.json()["status"] in {"ok", "empty"}
        assert r_maize.json()["msp"]["crop_id"] == "maize"

        r_markets = client.get("/v1/mandi/markets", params={"state": "Karnataka"})
        assert r_markets.status_code == 200
        mk_data = r_markets.json()
        assert mk_data["status"] in {"ok", "empty"}
        if mk_data["status"] == "ok":
            assert mk_data["count"] > 0
        else:
            # Early morning IST before Karnataka APMCs upload arrivals: verify live All-India markets
            r_all_markets = client.get("/v1/mandi/markets", params={"state": ""})
            assert r_all_markets.status_code == 200
            all_mk = r_all_markets.json()
            assert all_mk["status"] == "ok"
            assert all_mk["count"] > 0

        # District with guaranteed no data -> must return honest empty state (never fabricated prices)
        r_empty = client.get(
            "/v1/mandi/prices",
            params={"state": "Karnataka", "district": "NoSuchDistrictXYZ", "commodity": "ragi"},
        )
        assert r_empty.status_code == 200
        eb = r_empty.json()
        assert eb["status"] == "empty"
        assert eb["records"] == []
        assert eb["msp"]["crop_id"] == "ragi"
