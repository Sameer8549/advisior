"""Unit tests for Soil Health Card parser, Planner/ICS, Storage/Push/Feedback/Stats, Share, and KVK."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers.registry import ProviderRegistry
from app.services.push import dispatch_due_push_reminders


def _make_sarvam_zip(content_md: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("document.md", content_md.encode("utf-8"))
    return buf.getvalue()


def _valid_fake_jpeg(size_bytes: int = 512) -> bytes:
    return b"\xff\xd8\xff\xe0" + b"JFIF" + (b"\x11" * max(0, size_bytes - 8))


def test_soil_card_parse_en_tables_card_advice_and_feeds_recommend(tmp_path: Path) -> None:
    html_md = """
    <table>
      <tr><th>Parameter</th><th>Test Value</th><th>Unit</th><th>Rating</th></tr>
      <tr><td>pH</td><td>6.8</td><td></td><td>Neutral</td></tr>
      <tr><td>EC</td><td>0.42</td><td>dS/m</td><td>Normal</td></tr>
      <tr><td>Organic Carbon (OC)</td><td>0.65</td><td>%</td><td>Medium</td></tr>
      <tr><td>Available Nitrogen (N)</td><td>290</td><td>kg/ha</td><td>Medium</td></tr>
      <tr><td>Available Phosphorus (P)</td><td>26</td><td>kg/ha</td><td>Medium</td></tr>
      <tr><td>Available Potassium (K)</td><td>210</td><td>kg/ha</td><td>High</td></tr>
    </table>
    <table>
      <tr><th colspan="3">Fertilizer Recommendations for Reference Yield</th></tr>
      <tr><th>Sl. No.</th><th>Crop &amp; Variety</th><th>Fertilizer Combination-1 for N P K</th></tr>
      <tr><td>1</td><td>Ragi</td><td>Urea 45 kg + DAP 25 kg + MOP 20 kg per acre (printed test)</td></tr>
    </table>
    """
    zip_bytes = _make_sarvam_zip(html_md)

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/doc-ai/v1/job/parse"):
            return httpx.Response(200, json={"job_id": "job_123", "status": "completed"})
        if req.url.path.endswith("/download-url"):
            return httpx.Response(200, json={"url": "https://downloads.sarvam.example/out.zip"})
        if "downloads.sarvam.example" in str(req.url):
            return httpx.Response(200, content=zip_bytes)
        return httpx.Response(200, json={"data": []})

    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "sc1.db"), SARVAM_API_KEY="test-sarvam"),
        provider_transport=httpx.MockTransport(handler),
    )
    with TestClient(app) as client:
        r = client.post(
            "/v1/soil-card/parse?lang=en",
            files={"file": ("card.jpg", _valid_fake_jpeg(600), "image/jpeg")},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["fallback"] is None
        assert body["ph"] == 6.8
        assert body["n"] == 290.0
        assert body["p"] == 26.0
        assert body["k"] == 210.0
        assert body["ec"] == 0.42
        assert body["organic_carbon"] == 0.65
        assert body["confidence"] >= 0.85
        assert body["uncertain_fields"] == []
        assert body["recommendations_label"] == "from your card"
        assert len(body["card_recommendations"]) == 1
        assert "Ragi" in body["card_recommendations"][0]
        assert body["in_memory_only"] is True

        rec = client.post(
            "/v1/recommend",
            json={
                "soil": "red",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
                "locale": "en",
                "soil_card": {"n": body["n"], "p": body["p"], "k": body["k"], "ph": body["ph"]},
            },
        )
        assert rec.status_code == 200
        rec_body = rec.json()
        assert len(rec_body["recommendations"]) == 3


def test_soil_card_multilingual_out_of_range_and_uncertain_flags(tmp_path: Path) -> None:
    kn_md = """
    | ಕ್ರ.ಸಂ | ಗುಣಲಕ್ಷಣ | ಮೌಲ್ಯ | ಘಟಕ |
    | --- | --- | --- | --- |
    | 1 | ರಸಸಾರ (pH) | 14.5 | |
    | 2 | ಸಾರಜನಕ (N) | 240 | kg/ha |
    | 3 | ರಂಜಕ (P) | | kg/ha |
    | 4 | ಪೊಟ್ಯಾಶ್ (K) | 180 | kg/ha |
    """
    zip_bytes = _make_sarvam_zip(kn_md)

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/doc-ai/v1/job/parse"):
            return httpx.Response(200, json={"job_id": "job_kn", "status": "completed"})
        if req.url.path.endswith("/download-url"):
            return httpx.Response(200, json={"url": "https://downloads.sarvam.example/kn.zip"})
        if "downloads.sarvam.example" in str(req.url):
            return httpx.Response(200, content=zip_bytes)
        return httpx.Response(200, json={"data": []})

    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "sc_kn.db"), SARVAM_API_KEY="test-sarvam"),
        provider_transport=httpx.MockTransport(handler),
    )
    with TestClient(app) as client:
        r = client.post(
            "/v1/soil-card/parse?lang=kn",
            files={"file": ("card_kn.jpg", _valid_fake_jpeg(600), "image/jpeg")},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "partial"
        assert body["ph"] is None  # 14.5 rejected outside [3, 10]
        assert body["n"] == 240.0
        assert body["p"] is None
        assert body["k"] == 180.0
        reasons = {u["field"]: u["reason"] for u in body["uncertain_fields"]}
        assert reasons["ph"] == "out_of_range"
        assert reasons["p"] == "missing"
        assert body["card_recommendations"] == []


def test_soil_card_10mb_and_unreadable_image_and_timeout(tmp_path: Path) -> None:
    def timeout_handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=req)

    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "sc_err.db"), SARVAM_API_KEY="test-sarvam"),
        provider_transport=httpx.MockTransport(timeout_handler),
    )
    with TestClient(app) as client:
        # 1. Exact 10 MB image upload -> clean manual fallback without storing
        big_img = _valid_fake_jpeg(10 * 1024 * 1024)
        r_big = client.post(
            "/v1/soil-card/parse",
            files={"file": ("big.jpg", big_img, "image/jpeg")},
        )
        assert r_big.status_code == 200
        assert r_big.json()["fallback"] == "manual"
        assert r_big.json()["fallback_reason"] == "image_too_large"

        # 2. Unreadable/corrupt non-image bytes -> manual fallback immediately
        r_bad = client.post(
            "/v1/soil-card/parse",
            files={"file": ("bad.jpg", b"not-a-valid-image-payload-at-all-123456", "image/jpeg")},
        )
        assert r_bad.status_code == 200
        assert r_bad.json()["fallback"] == "manual"
        assert r_bad.json()["fallback_reason"] == "unreadable_image"

        # 3. Upstream timeout -> clean manual fallback
        r_to = client.post(
            "/v1/soil-card/parse",
            files={"file": ("card.jpg", _valid_fake_jpeg(600), "image/jpeg")},
        )
        assert r_to.status_code == 200
        assert r_to.json()["fallback"] == "manual"
        assert r_to.json()["fallback_reason"] == "vision_provider_error"


def test_planner_saved_field_and_ics_export(tmp_path: Path) -> None:
    def weather_handler(req: httpx.Request) -> httpx.Response:
        if "api.open-meteo.com" in str(req.url):
            return httpx.Response(
                200,
                json={
                    "latitude": 12.9716,
                    "longitude": 77.5946,
                    "daily": {
                        "time": ["2026-12-10", "2026-12-11"],
                        "temperature_2m_max": [28.0, 29.0],
                        "temperature_2m_min": [18.0, 19.0],
                        "precipitation_sum": [0.0, 42.0],
                        "wind_speed_10m_max": [10.0, 14.0],
                        "et0_fao_evapotranspiration_sum": [4.0, 3.2],
                    },
                    "hourly": {
                        "time": ["2026-12-10T06:00", "2026-12-11T06:00"],
                        "precipitation": [0.0, 12.0],
                        "soil_moisture_0_to_1cm": [0.22, 0.25],
                    },
                },
            )
        return httpx.Response(200, json={})

    app = create_app(
        Settings(_env_file=None, DB_PATH=str(tmp_path / "planner.db")),
        provider_transport=httpx.MockTransport(weather_handler),
    )
    with TestClient(app) as client:
        f_res = client.post(
            "/v1/fields",
            json={
                "anonymous_id": "anon_farmer_001",
                "field_label": "North Plot",
                "soil": "red",
                "season": "kharif",
                "rain": "medium",
                "water": "rainfed",
                "crop_id": "ragi",
                "lat": 12.9716,
                "lon": 77.5946,
                "sowing_date": "2026-06-15",
            },
        )
        assert f_res.status_code == 200
        field_id = f_res.json()["id"]

        p_res = client.get(f"/v1/planner?field_id={field_id}&lang=kn")
        assert p_res.status_code == 200
        plan = p_res.json()
        assert plan["crop_id"] == "ragi"
        assert plan["verification"] == "TODO-VERIFY"
        assert plan["sowing_date"] == "2026-06-15"
        assert plan["expected_harvest_start"] > "2026-06-15"
        assert plan["forecast_status"] == "ok"
        assert len(plan["forecast_days"]) == 2
        assert any(al["code"] == "heavy_rain" for al in plan["alerts"])

        ics_res = client.post(
            "/v1/planner/ics",
            json={
                "crop_id": "ragi",
                "season": "kharif",
                "sowing_date": "2026-06-15",
                "field_label": "North Plot",
            },
        )
        assert ics_res.status_code == 200
        assert "text/calendar" in ics_res.headers["content-type"]
        assert "BEGIN:VCALENDAR" in ics_res.text
        assert "BEGIN:VEVENT" in ics_res.text
        assert "DTSTART;VALUE=DATE:20260615" in ics_res.text


@pytest.mark.asyncio
async def test_push_subscription_round_trip_and_scheduler_dispatch(tmp_path: Path) -> None:
    db_file = tmp_path / "push.db"

    def weather_handler(req: httpx.Request) -> httpx.Response:
        if "api.open-meteo.com" in str(req.url):
            return httpx.Response(
                200,
                json={
                    "latitude": 12.9716,
                    "longitude": 77.5946,
                    "daily": {
                        "time": ["2026-12-10"],
                        "temperature_2m_max": [40.5],  # heat alert!
                        "temperature_2m_min": [24.0],
                        "precipitation_sum": [45.0],  # heavy rain alert!
                        "wind_speed_10m_max": [12.0],
                        "et0_fao_evapotranspiration_sum": [5.0],
                    },
                    "hourly": {"time": ["2026-12-10T06:00"], "precipitation": [15.0]},
                },
            )
        return httpx.Response(200, json={})

    # 1. Default unverified store -> push stays disabled cleanly
    app = create_app(
        Settings(_env_file=None, DB_PATH=str(db_file)),
        provider_transport=httpx.MockTransport(weather_handler),
    )
    with TestClient(app) as client:
        st0 = client.get("/v1/push/status").json()
        assert st0["push_enabled"] is False
        assert st0["data_loss_risk"] is True
        assert "PWA" in st0["ios_pwa_note"]

        sub = client.post(
            "/v1/push/subscribe",
            json={
                "anonymous_id": "anon_push_01",
                "endpoint": "https://fcm.googleapis.com/fcm/send/example-token-123",
                "keys": {"p256dh": "BTestPublicKey12345678", "auth": "AuthSecret1234"},
                "crop_id": "ragi",
                "season": "kharif",
                "lang": "en",
            },
        )
        assert sub.status_code == 200
        assert sub.json()["push_enabled"] is False

        st1 = client.get("/v1/push/status").json()
        assert st1["subscriptions_count"] == 1

        # Calling dispatch while unverified store keeps it disabled
        res_off = await dispatch_due_push_reminders(
            app.state.storage,
            registry=app.state.providers,
            settings=app.state.settings,
        )
        assert res_off["enabled"] is False
        assert res_off["sent"] == 0

        # Verified store + VAPID keys -> dispatches rain/heat alerts via sender hook
        verified_cfg = Settings(
            _env_file=None,
            DB_PATH=str(db_file),
            VAPID_PUBLIC_KEY="BPTestKey",
            VAPID_PRIVATE_KEY="PrivateKeyTest",
            PERSISTENT_STORE_VERIFIED=True,
        )
        sent_calls: list[dict] = []
        reg = ProviderRegistry(verified_cfg, transport=httpx.MockTransport(weather_handler))
        try:
            res_on = await dispatch_due_push_reminders(
                app.state.storage,
                registry=reg,
                settings=verified_cfg,
                sender=lambda sub_info, data, key, claims: sent_calls.append(
                    {"sub": sub_info, "data": json.loads(data), "claims": claims}
                ),
            )
            assert res_on["enabled"] is True
            assert res_on["sent"] == 1
            assert "Finger millet" in sent_calls[0]["data"]["title"]
        finally:
            await reg.aclose()

        unsub = client.request(
            "DELETE",
            "/v1/push/unsubscribe",
            json={"endpoint": "https://fcm.googleapis.com/fcm/send/example-token-123"},
        )
        assert unsub.status_code == 200
        assert unsub.json()["deleted"] is True


def test_feedback_stats_export_share_text_and_kvk(tmp_path: Path) -> None:
    app = create_app(Settings(_env_file=None, DB_PATH=str(tmp_path / "comm.db")))
    with TestClient(app) as client:
        fb = client.post(
            "/v1/feedback",
            json={
                "anonymous_id": "anon_user_77",
                "rating": 5,
                "helpful": True,
                "crop_id": "ragi",
                "lang": "kn",
                "category": "recommendation",
            },
        )
        assert fb.status_code == 200

        st = client.get("/v1/stats").json()
        assert st["total_feedback"] == 1
        assert st["helpful_count"] == 1
        assert st["average_rating"] == 5.0
        assert st["data_loss_risk"] is True
        assert "anon_user_77" not in json.dumps(st)

        exported = app.state.storage.export_all()
        assert len(exported["feedback"]) == 1

        for lang in ("en", "kn", "hi", "te", "ta"):
            sh = client.get(
                f"/v1/share/text?crop_id=ragi&fit=5&soil=red&season=kharif&rain=medium&water=rainfed&lang={lang}"
            )
            assert sh.status_code == 200
            assert sh.json()["language"] == lang
            assert sh.json()["text"].strip()

        kvk = client.get("/v1/kvk?lang=en").json()
        assert kvk["open_dataset_available"] is False
        assert kvk["directory_url"] == "https://kvk.icar.gov.in/"
