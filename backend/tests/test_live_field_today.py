"""Live contract tests for GET /v1/field/{id}/today across 8 Karnataka points."""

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
def test_live_field_today_eight_karnataka_points(city: str, lat: float, lon: float) -> None:
    settings = get_settings()
    if settings.LIVE_TEST_BUDGET_OPEN_METEO < 8:
        pytest.skip("LIVE_TEST_BUDGET_OPEN_METEO < 8 required")

    app = create_app(Settings())
    with TestClient(app) as client:
        cf = client.post(
            "/v1/fields",
            json={
                "anonymous_id": "anon_live_today_1",
                "field_label": f"{city} Live Plot",
                "soil": "red",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
                "crop_id": "ragi",
                "lat": lat,
                "lon": lon,
                "sowing_date": "2026-10-15",
            },
        )
        assert cf.status_code == 200
        fid = cf.json()["id"]

        rt = client.get(f"/v1/field/{fid}/today", params={"lang": "en"})
        assert rt.status_code == 200
        body = rt.json()
        assert body["forecast_status"] == "ok", f"{city} failed"
        assert len(body["actions"]) <= 3
        assert body["stage"] is not None
        assert len(body["stages"]) == 5
        for act in body["actions"]:
            assert act["source"] == "Open-Meteo 7-day forecast"
            assert act["fetched_at"]
            assert act["verification"] == "TODO-VERIFY"
