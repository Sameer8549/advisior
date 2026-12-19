"""Chaos resilience tests: kill each external provider one by one and all at once."""

from __future__ import annotations

import io
import wave
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 3200)
    return buf.getvalue()


def _chaos_transport(killed_hosts: set[str], mode: str = "503") -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host.lower()
        if any(k in host for k in killed_hosts):
            if mode == "timeout":
                raise httpx.ConnectTimeout("chaos timeout", request=request)
            if mode == "429":
                return httpx.Response(
                    429,
                    headers={"Retry-After": "1"},
                    json={"error": "rate limited"},
                )
            if mode == "bad_json":
                return httpx.Response(200, content=b"{not-json", headers={"content-type": "application/json"})
            return httpx.Response(503, json={"error": "provider killed"})
        return httpx.Response(503, json={"error": "unexpected external call"})

    return httpx.MockTransport(handler)


@pytest.mark.parametrize("mode", ["503", "429", "timeout", "bad_json"])
def test_open_meteo_killed_returns_unavailable_not_500(tmp_path: Path, mode: str):
    cfg = Settings(DB_PATH=str(tmp_path / f"om_{mode}.db"))
    app = create_app(cfg, provider_transport=_chaos_transport({"open-meteo"}, mode=mode))
    with TestClient(app) as client:
        w = client.get("/v1/weather", params={"lat": 12.97, "lon": 77.59})
        assert w.status_code == 200
        assert w.json()["status"] == "unavailable"

        # Deterministic ranking stays healthy
        rec = client.post(
            "/v1/recommend",
            json={"soil": "black", "season": "kharif", "rain": "medium", "water": "rainfed"},
        )
        assert rec.status_code == 200
        assert len(rec.json()["recommendations"]) == 3


def test_agmarknet_killed_returns_unavailable_with_msp(tmp_path: Path):
    cfg = Settings(DB_PATH=str(tmp_path / "ag.db"), DATA_GOV_IN_API_KEY="dummy_key")
    app = create_app(cfg, provider_transport=_chaos_transport({"data.gov.in"}))
    with TestClient(app) as client:
        m = client.get(
            "/v1/mandi/prices",
            params={"state": "Karnataka", "district": "Bengaluru", "commodity": "jowar"},
        )
        assert m.status_code == 200
        assert m.json()["status"] == "unavailable"


def test_groq_sarvam_gnani_killed_degrade_gracefully(tmp_path: Path):
    cfg = Settings(
        DB_PATH=str(tmp_path / "all_ai.db"),
        SARVAM_API_KEY="dummy_sarvam",
        GNANI_API_KEY="dummy_gnani",
        GROQ_API_KEY="dummy_groq",
    )
    app = create_app(
        cfg,
        provider_transport=_chaos_transport({"api.groq.com", "api.sarvam.ai", "api.vachana.ai"}),
    )
    with TestClient(app) as client:
        # Voice falls back cleanly to tiles (never 500)
        v = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("clip.wav", _wav_bytes(), "audio/wav")},
            data={"lang": "en"},
        )
        assert v.status_code == 200
        assert v.json()["fallback"] == "tiles"

        # Ask falls back cleanly to cited extractive answer + KCC helpline
        ask = client.post(
            "/v1/ask",
            json={"question": "What is PM-KISAN?", "lang": "en", "ui_lang": "en"},
        )
        assert ask.status_code == 200
        assert "1800-180-1551" in ask.text or "PM-KISAN" in ask.text


def test_all_external_providers_killed_core_stays_up(tmp_path: Path):
    cfg = Settings(
        DB_PATH=str(tmp_path / "total.db"),
        SARVAM_API_KEY="dummy_s",
        GNANI_API_KEY="dummy_g",
        GROQ_API_KEY="dummy_q",
        DATA_GOV_IN_API_KEY="dummy_d",
    )
    app = create_app(
        cfg,
        provider_transport=_chaos_transport(
            {"open-meteo", "data.gov.in", "groq", "sarvam", "vachana"}
        ),
    )
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/v1/version").status_code == 200
        assert client.get("/v1/flags").status_code == 200
        rec = client.post(
            "/v1/recommend",
            json={"soil": "red", "season": "kharif", "rain": "medium", "water": "rainfed"},
        )
        assert rec.status_code == 200
        assert len(rec.json()["recommendations"]) == 3
