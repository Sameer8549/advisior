"""Unit tests for Agmarknet mandi prices, nearest sorting, MSP metadata, and ranking independence."""

from __future__ import annotations

from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _agmarknet_handler(req: httpx.Request) -> httpx.Response:
    if "data.gov.in" not in str(req.url):
        return httpx.Response(200, json={"data": []})

    district_filter = req.url.params.get("filters[district]", "")
    all_records = [
        {
            "state": "Karnataka",
            "district": "Kalaburagi",
            "market": "Kalaburagi APMC",
            "commodity": "Red gram/Arhar/Tur(whole)",
            "variety": "Red Gram",
            "grade": "FAQ",
            "arrival_date": "09/12/2026",
            "min_price": "7200",
            "max_price": "8100",
            "modal_price": "7850",
        },
        {
            "state": "Karnataka",
            "district": "Raichur",
            "market": "Raichur APMC",
            "commodity": "Red gram/Arhar/Tur(whole)",
            "variety": "Red Gram",
            "grade": "FAQ",
            "arrival_date": "09/12/2026",
            "min_price": "7400",
            "max_price": "8200",
            "modal_price": "7950",
        },
        {
            "state": "Karnataka",
            "district": "Bengaluru",
            "market": "Binny Mill APMC",
            "commodity": "Paddy(Common)",
            "variety": "Common",
            "grade": "FAQ",
            "arrival_date": "09/12/2026",
            "min_price": "2200",
            "max_price": "2500",
            "modal_price": "2380",
        },
    ]
    if district_filter:
        matched = [r for r in all_records if r["district"].lower() == district_filter.lower()]
    else:
        matched = all_records
    return httpx.Response(200, json={"total": len(matched), "count": len(matched), "records": matched})


def test_mandi_prices_crop_mapping_nearest_sort_and_msp(tmp_path: Path) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            DB_PATH=str(tmp_path / "m.db"),
            DATA_GOV_IN_API_KEY="test-key-123",
        ),
        provider_transport=httpx.MockTransport(_agmarknet_handler),
    )
    with TestClient(app) as client:
        # Reference lat/lon near Raichur -> Raichur APMC sorted before Kalaburagi APMC
        r = client.get(
            "/v1/mandi/prices",
            params={
                "state": "Karnataka",
                "commodity": "tur",
                "lat": 16.21,
                "lon": 77.34,
                "locale": "kn",
            },
        )
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["historical_supported"] is False
        assert "Red gram/Arhar/Tur(whole)" in body["mapped_commodities"]
        assert len(body["records"]) == 2
        assert body["records"][0]["district"] == "Raichur"
        assert body["records"][0]["modal_price"] == 7950.0
        assert body["msp"]["crop_id"] == "tur"
        assert body["msp"]["verification"] == "TODO-VERIFY"
        assert body["msp"]["source_url"].startswith("https://")

        # Markets list for Bengaluru
        rm = client.get("/v1/mandi/markets", params={"state": "Karnataka", "district": "Bengaluru"})
        assert rm.status_code == 200
        assert rm.json()["markets"] == ["Binny Mill APMC"]

        # District with no data -> honest empty state
        re = client.get(
            "/v1/mandi/prices",
            params={"state": "Karnataka", "district": "Udupi", "commodity": "tur"},
        )
        assert re.status_code == 200
        assert re.json()["status"] == "empty"
        assert re.json()["records"] == []
        assert re.json()["msp"]["crop_id"] == "tur"


def test_mandi_unavailable_without_key_and_ranking_never_uses_prices(tmp_path: Path) -> None:
    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "m2.db"), DATA_GOV_IN_API_KEY=""),
        provider_transport=httpx.MockTransport(_agmarknet_handler),
    )
    with TestClient(app) as client:
        r = client.get("/v1/mandi/prices", params={"state": "Karnataka", "commodity": "rice"})
        assert r.status_code == 200
        assert r.json()["status"] == "unavailable"
        assert r.json()["records"] == []
        assert r.json()["msp"]["crop_id"] == "rice"

        # Verify crop ranking endpoint never depends on mandi prices or MSP state
        payload = {
            "soil": "black",
            "season": "kharif",
            "rain": "medium",
            "water": "rainfed",
            "locale": "en",
        }
        rec_no_key = client.post("/v1/recommend", json=payload)
        assert rec_no_key.status_code == 200
        names_no_key = [c["name"] for c in rec_no_key.json()["recommendations"]]
        assert len(names_no_key) == 3

    app_with_key = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "m3.db"), DATA_GOV_IN_API_KEY="test-key-123"),
        provider_transport=httpx.MockTransport(_agmarknet_handler),
    )
    with TestClient(app_with_key) as client_with_key:
        rec_with_key = client_with_key.post("/v1/recommend", json=payload)
        assert rec_with_key.status_code == 200
        names_with_key = [c["name"] for c in rec_with_key.json()["recommendations"]]
        assert names_with_key == names_no_key
