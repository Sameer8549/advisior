"""Tests for non-blocking background warm-up, /ready statuses, and WhatsApp fail-closed."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, validate_whatsapp_fail_closed
from app.main import create_app


def _cfg(tmp_path: Path, **overrides: object) -> Settings:
    base: dict[str, object] = {
        "DB_PATH": str(tmp_path / "readiness.db"),
        "WHATSAPP_ENABLED": False,
        "EXPERT_REVIEW_ENABLED": False,
        "SENTRY_ENABLED": False,
        "SATELLITE_NDVI_ENABLED": False,
        "STARTUP_VALIDATE_TIMEOUT_SECONDS": 0.5,
        "ASK_KB_WAIT_SECONDS": 0.2,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def test_recommend_works_with_ml_used_false_before_model_loaded(tmp_path: Path) -> None:
    app = create_app(_cfg(tmp_path))
    app.state.model_status = None
    client = TestClient(app)  # Do not trigger lifespan warm-up
    res = client.post(
        "/v1/recommend",
        json={
            "soil": "black",
            "season": "kharif",
            "rain": "medium",
            "water": "rainfed",
            "locale": "en",
            "soil_card": {"n": 90, "p": 42, "k": 43, "ph": 6.5},
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert len(body["recommendations"]) == 3
    assert body["ml_used"] is False


def test_ask_returns_503_warming_up_with_retry_after_when_kb_not_ready(tmp_path: Path) -> None:
    app = create_app(_cfg(tmp_path, ASK_KB_WAIT_SECONDS=0.15))
    app.state.kb_ready = asyncio.Event()  # unset => simulating warming up
    client = TestClient(app)
    res = client.post(
        "/v1/ask",
        json={"question": "What is PM-KISAN?", "lang": "en"},
    )
    assert res.status_code == 503
    assert res.headers.get("retry-after") == "3"
    assert res.json()["status"] == "warming_up"


def test_ready_reports_all_warmup_items_and_timeout_marks_unverified(tmp_path: Path) -> None:
    async def _slow_validate() -> list[str]:
        await asyncio.sleep(5.0)
        return []

    app = create_app(_cfg(tmp_path, STARTUP_VALIDATE_TIMEOUT_SECONDS=0.5))
    with patch(
        "app.providers.registry.ProviderRegistry.startup_validate",
        new=AsyncMock(side_effect=_slow_validate),
    ):
        with TestClient(app) as client:
            # Wait briefly for 0.5s timeout task to settle inside lifespan
            import time

            deadline = time.monotonic() + 12.0
            body = {}
            while time.monotonic() < deadline:
                res = client.get("/ready")
                body = res.json()
                pv = body.get("checks", {}).get("warmup", {}).get("provider_validation", {})
                if pv.get("status") == "unverified":
                    break
                time.sleep(0.1)

            warmup = body["checks"]["warmup"]
            for key in ("rules", "model", "kb", "db", "provider_validation"):
                assert key in warmup
            assert warmup["rules"]["status"] == "ready"
            assert warmup["provider_validation"]["status"] == "unverified"


def test_production_without_persistent_store_honestly_disables_feedback_and_stats(
    tmp_path: Path,
) -> None:
    app = create_app(
        _cfg(
            tmp_path,
            APP_ENV="production",
            PERSISTENT_STORE_VERIFIED=False,
        )
    )
    with TestClient(app) as client:
        fb = client.post(
            "/v1/feedback",
            json={
                "anonymous_id": "anon-pilot-123",
                "crop_id": "jowar",
                "helpful": True,
                "rating": 5,
                "lang": "en",
            },
        )
        assert fb.status_code == 200
        body = fb.json()
        assert body["stored"] is False
        assert "not stored in this pilot" in (body.get("note") or "").lower()

        stats = client.get("/v1/stats")
        assert stats.status_code == 503
        assert "disabled" in stats.json()["detail"].lower()


def test_whatsapp_enabled_without_credentials_refuses_to_start(tmp_path: Path) -> None:
    twilio_missing = _cfg(
        tmp_path,
        WHATSAPP_ENABLED=True,
        WHATSAPP_PROVIDER="twilio",
        WHATSAPP_TWILIO_ACCOUNT_SID="",
        WHATSAPP_TWILIO_AUTH_TOKEN="",
        WHATSAPP_TWILIO_FROM="",
    )
    with pytest.raises(RuntimeError, match="WHATSAPP_ENABLED=true"):
        validate_whatsapp_fail_closed(twilio_missing)

    meta_missing = _cfg(
        tmp_path,
        WHATSAPP_ENABLED=True,
        WHATSAPP_PROVIDER="meta",
        WHATSAPP_SEND_IMAGES=False,
        WHATSAPP_META_APP_SECRET="",
        WHATSAPP_META_ACCESS_TOKEN="",
        WHATSAPP_META_PHONE_NUMBER_ID="",
        WHATSAPP_META_VERIFY_TOKEN="",
    )
    with pytest.raises(RuntimeError, match="WHATSAPP_META_APP_SECRET"):
        validate_whatsapp_fail_closed(meta_missing)
