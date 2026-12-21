"""Tests for Catalyst deploy hardening: safe voice fallbacks, global 500 JSON handler,
proxy-hop diagnostic, cost-aware rate limits, daily provider budgets, and build metadata."""

from __future__ import annotations

import asyncio
import json
import wave
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers.base import ProviderBudget, ProviderError
from app.schemas import VoiceSpeakRequest
from app.services.soil_card import SOIL_CARD_TIMEOUT_SECONDS
from app.services.voice import speak_voice, transcribe_voice


def _settings(tmp_path: Path, **overrides) -> Settings:
    base = {
        "DB_PATH": str(tmp_path / "hardening.db"),
        "WHATSAPP_ENABLED": False,
        "SARVAM_API_KEY": "dummy-sarvam-key",
        "GNANI_API_KEY": "dummy-gnani-key",
        "GROQ_API_KEY": "dummy-groq-key",
    }
    base.update(overrides)
    return Settings(**base)


def _tiny_wav() -> bytes:
    buf = BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()


def test_soil_card_timeout_capped_at_18s() -> None:
    assert SOIL_CARD_TIMEOUT_SECONDS <= 18.0


def test_voice_speak_and_transcribe_never_500_on_cache_or_provider_failure(tmp_path: Path) -> None:
    # Make a regular file where a directory is expected so mkdir/write fails with OSError.
    blocked_cache = tmp_path / "not_a_dir"
    blocked_cache.write_text("blocker", encoding="utf-8")

    # 1. Provider succeeds, cache write fails -> still returns 200 audio with request_id.
    def _ok_tts(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"audios": ["UklGRg=="], "request_id": "tts-1"})

    cfg = _settings(tmp_path, TTS_CACHE_DIR=str(blocked_cache))
    app = create_app(cfg, provider_transport=httpx.MockTransport(_ok_tts))
    with TestClient(app) as client:
        r = client.post(
            "/v1/voice/speak",
            json={"text": "Hello", "lang": "en"},
            headers={"X-Request-ID": "req-tts-ok"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["provider"] == "sarvam"
        assert body["audio_base64"] == "UklGRg=="
        assert body["request_id"] == "req-tts-ok"

    # 2. Corrupt cache file does not crash speak_voice.
    corrupt_dir = tmp_path / "corrupt_cache"
    corrupt_dir.mkdir()
    (corrupt_dir / "bad.json").write_text("{not-json", encoding="utf-8")
    res_corrupt = asyncio.run(
        speak_voice(
            VoiceSpeakRequest(text="Hi", lang="en"),
            registry=app.state.providers,
            settings=cfg,
            cache_dir=corrupt_dir,
            request_id="req-corrupt",
        )
    )
    assert res_corrupt.provider == "sarvam"
    assert res_corrupt.request_id == "req-corrupt"

    # 3. Both TTS providers raise unexpected RuntimeError -> returns fallback="browser", never 500.
    app2 = create_app(
        _settings(tmp_path),
        provider_transport=httpx.MockTransport(lambda _req: httpx.Response(503, json={"detail": "mock"})),
    )
    with TestClient(app2) as client:
        app2.state.providers.sarvam.tts = AsyncMock(side_effect=RuntimeError("boom-sarvam"))
        app2.state.providers.gnani.tts = AsyncMock(side_effect=ValueError("boom-gnani"))
        r_fb = client.post(
            "/v1/voice/speak",
            json={"text": "Hello", "lang": "kn"},
            headers={"X-Request-ID": "req-tts-fb"},
        )
        assert r_fb.status_code == 200
        fb = r_fb.json()
        assert fb["fallback"] == "browser"
        assert fb["fallback_used"] is True
        assert fb["request_id"] == "req-tts-fb"

        # 4. All STT providers raise unexpected errors -> returns fallback="tiles", never 500.
        app2.state.providers.sarvam.stt = AsyncMock(side_effect=RuntimeError("boom-stt"))
        app2.state.providers.gnani.stt = AsyncMock(side_effect=ValueError("boom-gnani-stt"))
        app2.state.providers.groq.transcribe = AsyncMock(side_effect=OSError("boom-groq-stt"))
        res_stt = asyncio.run(
            transcribe_voice(
                _tiny_wav(),
                filename="test.wav",
                content_type="audio/wav",
                lang="en",
                declared_duration_s=0.1,
                registry=app2.state.providers,
                request_id="req-stt-fb",
            )
        )
        assert res_stt.fallback == "tiles"
        assert res_stt.fallback_used is True
        assert res_stt.request_id == "req-stt-fb"


def test_global_exception_handler_returns_json_with_request_id_no_traceback(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path))

    @app.get("/v1/_boom_test")
    async def _boom() -> dict:
        raise RuntimeError("secret-internal-detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        r = client.get("/v1/_boom_test", headers={"X-Request-ID": "req-boom-1"})
        assert r.status_code == 500
        body = r.json()
        assert body["request_id"] == "req-boom-1"
        assert "Traceback" not in r.text
        assert "secret-internal-detail" not in r.text


def test_proxy_hops_debug_endpoint_gated_and_omits_ips(tmp_path: Path) -> None:
    # Disabled by default -> 404
    with TestClient(create_app(_settings(tmp_path, DEBUG_TOOLS=False, PROXY_DEBUG_TOKEN="tok-123"))) as c:
        assert c.get("/v1/debug/proxy-hops", headers={"X-Proxy-Debug-Token": "tok-123"}).status_code == 404

    # Enabled without token configured -> 404
    with TestClient(create_app(_settings(tmp_path, DEBUG_TOOLS=True, PROXY_DEBUG_TOKEN=""))) as c:
        assert c.get("/v1/debug/proxy-hops", headers={"X-Proxy-Debug-Token": "anything"}).status_code == 404

    # Enabled with token -> wrong token 403; valid token returns ONLY count + header names (zero IPs)
    with TestClient(create_app(_settings(tmp_path, DEBUG_TOOLS=True, PROXY_DEBUG_TOKEN="tok-123"))) as c:
        assert c.get("/v1/debug/proxy-hops", headers={"X-Proxy-Debug-Token": "wrong"}).status_code == 403
        ok = c.get(
            "/v1/debug/proxy-hops",
            headers={
                "X-Proxy-Debug-Token": "tok-123",
                "X-Forwarded-For": "203.0.113.10, 10.0.0.1",
                "X-Real-IP": "203.0.113.10",
                "X-Forwarded-Proto": "https",
            },
        )
        assert ok.status_code == 200
        data = ok.json()
        assert data == {
            "xff_count": 2,
            "forwarding_headers": ["x-forwarded-for", "x-forwarded-proto", "x-real-ip"],
        }
        assert "203.0.113.10" not in json.dumps(data)
        assert "10.0.0.1" not in json.dumps(data)


def test_expensive_rate_limit_localized_429_and_daily_budget(tmp_path: Path) -> None:
    cfg = _settings(tmp_path, RATE_LIMIT_MAX_REQUESTS=60, RATE_LIMIT_EXPENSIVE_PER_MIN=2)
    dummy_transport = httpx.MockTransport(lambda _req: httpx.Response(503, json={"detail": "mock"}))
    app = create_app(cfg, provider_transport=dummy_transport)
    with TestClient(app) as client:
        app.state.providers.sarvam.tts = AsyncMock(
            side_effect=ProviderError(provider="sarvam", code="budget_exceeded", message="daily cap")
        )
        app.state.providers.gnani.tts = AsyncMock(
            side_effect=ProviderError(provider="gnani", code="budget_exceeded", message="daily cap")
        )
        r1 = client.post("/v1/voice/speak", json={"text": "a", "lang": "kn"})
        r2 = client.post("/v1/voice/speak", json={"text": "b", "lang": "kn"})
        assert r1.status_code == 200 and r1.json()["fallback"] == "browser"
        assert "ಪ್ರಯತ್ನಿಸಿ" in r1.json()["detail"]
        assert r2.status_code == 200
        r3 = client.post(
            "/v1/voice/speak?lang=kn",
            json={"text": "c", "lang": "kn"},
            headers={"Accept-Language": "kn-IN,kn;q=0.9"},
        )
        assert r3.status_code == 429
        assert "ಪ್ರಯತ್ನಿಸಿ" in r3.json()["detail"]
        assert r3.json()["retry_after_seconds"] >= 1
        # Regular cheap endpoint still works (separate limiter)
        assert client.get("/v1/languages").status_code == 200

    # Daily budget resets cleanly on UTC date rollover
    b = ProviderBudget(max_calls=2, daily_reset=True, provider_name="sarvam")
    assert b.consume() is True
    assert b.consume() is True
    assert b.consume() is False
    b._day = "2020-01-01"
    assert b.consume() is True


def test_ready_includes_git_sha_and_build_time(tmp_path: Path) -> None:
    cfg = _settings(tmp_path, GIT_SHA="abc1234", BUILD_TIME="2026-12-21T10:00:00Z")
    with TestClient(create_app(cfg)) as client:
        r = client.get("/ready")
        assert r.status_code == 200
        assert r.json()["version"] == {"git_sha": "abc1234", "build_time": "2026-12-21T10:00:00Z"}
        rv = client.get("/v1/version")
        assert rv.status_code == 200
        assert rv.json()["git_sha"] == "abc1234"
        assert rv.json()["build_time"] == "2026-12-21T10:00:00Z"
