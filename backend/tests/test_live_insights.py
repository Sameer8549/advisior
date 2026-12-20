"""Live contract & coverage tests for GET /v1/insights across 8 Karnataka points x 8 crops."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

pytestmark = pytest.mark.live

KARNATAKA_POINTS = [
    ("Bengaluru Rural", 13.2846, 77.6078, "red"),
    ("Mysuru", 12.2958, 76.6394, "red"),
    ("Belagavi", 15.8497, 74.4977, "black"),
    ("Kalaburagi", 17.3297, 76.8343, "black"),
    ("Dakshina Kannada", 12.9141, 74.8560, "laterite"),
    ("Shivamogga", 13.9299, 75.5681, "red"),
    ("Hassan", 13.0033, 76.1004, "red"),
    ("Raichur", 16.2120, 77.3439, "black"),
]

CROPS = ("tur", "jowar", "cotton", "rice", "maize", "ragi", "groundnut", "sugarcane")


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_TESTS", "1") == "0",
    reason="Live tests explicitly disabled via RUN_LIVE_TESTS=0",
)
def test_live_insights_eight_karnataka_points_all_eight_crops(tmp_path: Path) -> None:
    cfg = Settings(
        DB_PATH=str(tmp_path / "live_insights.db"),
        RATE_LIMIT_MAX_REQUESTS=600,
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        for idx, (district, lat, lon, soil) in enumerate(KARNATAKA_POINTS):
            if idx > 0:
                import time

                # Pace cold archive fetches to respect Open-Meteo weighted free-tier limits
                time.sleep(2.0)
            crop_id = CROPS[idx]
            resp = client.get(
                "/v1/insights",
                params={
                    "crop_id": crop_id,
                    "lat": lat,
                    "lon": lon,
                    "state": "Karnataka",
                    "district": district,
                    "season": "kharif",
                    "soil": soil,
                    "locale": "en",
                },
            )
            assert resp.status_code == 200, f"Failed for {district}/{crop_id}: {resp.text}"
            data = resp.json()
            assert data["rain_history"]["status"] == "ok"
            assert data["rain_history"]["years_total"] >= 25
            assert data["dry_spells"]["status"] == "ok"
            assert data["soil_profile"]["status"] in {"ok", "partial"}
            assert len(data["soil_profile"]["moisture_layers"]) == 5
            assert len(data["soil_profile"]["temperature_layers"]) == 4
            assert len(data["price"]["msp_history"]) >= 7
            assert data["price"]["forecast_supported"] is False
            assert len(data["takeaways"]) >= 2

        # Also exercise all 8 crops at Belagavi (ensuring cached archive keeps warm latency < 1.5s)
        for crop_id in CROPS:
            resp = client.get(
                "/v1/insights",
                params={
                    "crop_id": crop_id,
                    "lat": 15.8497,
                    "lon": 74.4977,
                    "state": "Karnataka",
                    "district": "Belagavi",
                    "season": "kharif",
                    "soil": "black",
                },
            )
            assert resp.status_code == 200
            d = resp.json()
            assert d["rain_history"]["cached"] is True
            assert d["latency_ms"] < 1500.0

        # District with yield data vs district/state without yield data (honest empty state)
        r_yes = client.get(
            "/v1/insights",
            params={
                "crop_id": "jowar",
                "lat": 15.8497,
                "lon": 74.4977,
                "state": "Karnataka",
                "district": "Belagavi",
                "season": "kharif",
                "soil": "black",
            },
        )
        assert r_yes.status_code == 200
        assert r_yes.json()["yield"]["scope"] == "district"
        assert r_yes.json()["yield"]["spearman_vs_rain"]["label"] == "association, not cause"

        r_no = client.get(
            "/v1/insights",
            params={
                "crop_id": "ragi",
                "lat": 28.6139,
                "lon": 77.2090,
                "state": "Delhi",
                "district": "New Delhi",
                "season": "kharif",
                "soil": "alluvial",
            },
        )
        assert r_no.status_code == 200
        assert r_no.json()["yield"]["status"] == "empty"
        assert r_no.json()["yield"]["scope"] == "none"
