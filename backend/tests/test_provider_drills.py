"""End-to-end provider failure drills across all FastAPI routes (no unhandled crashes)."""

from __future__ import annotations

import io
import json
import sqlite3
import wave
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _tiny_wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()


def _tiny_jpeg_bytes() -> bytes:
    # Minimal valid JPEG SOI + APP0 header + EOI bytes
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        DB_PATH=str(tmp_path / "drills.db"),
        SARVAM_API_KEY="bad-sarvam-key",
        GNANI_API_KEY="bad-gnani-key",
        GROQ_API_KEY="bad-groq-key",
        DATA_GOV_IN_API_KEY="bad-datagov-key",
        PROVIDER_MAX_RETRIES=1,
        PROVIDER_TIMEOUT_SECONDS=1.0,
    )


def _parse_sse(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    cur_ev = ""
    for line in raw.splitlines():
        if line.startswith("event:"):
            cur_ev = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            payload = json.loads(line.split(":", 1)[1].strip())
            events.append((cur_ev, payload))
    return events


def test_drill_invalid_api_keys_trigger_documented_fallbacks(tmp_path: Path) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if "/models" in req.url.path:
            return httpx.Response(401, json={"error": "invalid api key"})
        return httpx.Response(401, json={"error": "invalid credentials"})

    app = create_app(_settings(tmp_path), provider_transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        r_tr = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("voice.wav", _tiny_wav_bytes(), "audio/wav")},
            data={"lang": "en"},
        )
        assert r_tr.status_code == 200
        assert r_tr.json()["fallback"] == "tiles"

        r_sp = client.post("/v1/voice/speak", json={"text": "Black soil", "lang": "en"})
        assert r_sp.status_code == 200
        assert r_sp.json()["fallback"] == "browser"

        r_sc = client.post(
            "/v1/soil-card/parse",
            files={"file": ("card.jpg", _tiny_jpeg_bytes(), "image/jpeg")},
            data={"lang": "en"},
        )
        assert r_sc.status_code == 200
        assert r_sc.json()["fallback"] == "manual"

        r_md = client.get("/v1/mandi/prices?state=Karnataka&district=Bengaluru&commodity=ragi")
        assert r_md.status_code == 200
        assert r_md.json()["status"] == "unavailable"

        r_ask = client.post("/v1/ask", json={"question": "What is PM-KISAN?", "lang": "en"})
        assert r_ask.status_code == 200
        events = _parse_sse(r_ask.text)
        done = [p for ev, p in events if ev == "done"][-1]
        assert done["degraded"] is True
        assert done["safety_category"] == "degraded_fallback"
        assert len(done["citations"]) >= 1


def test_drill_timeouts_trigger_documented_fallbacks(tmp_path: Path) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if "/models" in req.url.path:
            return httpx.Response(200, json={"data": []})
        raise httpx.ReadTimeout("simulated timeout", request=req)

    app = create_app(_settings(tmp_path), provider_transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        r_w = client.get("/v1/weather?lat=12.97&lon=77.59")
        assert r_w.status_code == 200
        assert r_w.json()["status"] == "unavailable"

        r_md = client.get("/v1/mandi/prices?state=Karnataka&district=Bengaluru&commodity=tur")
        assert r_md.status_code == 200
        assert r_md.json()["status"] == "unavailable"

        r_tr = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("voice.wav", _tiny_wav_bytes(), "audio/wav")},
            data={"lang": "kn"},
        )
        assert r_tr.status_code == 200
        assert r_tr.json()["fallback"] == "tiles"

        r_sc = client.post(
            "/v1/soil-card/parse",
            files={"file": ("card.jpg", _tiny_jpeg_bytes(), "image/jpeg")},
        )
        assert r_sc.status_code == 200
        assert r_sc.json()["fallback"] == "manual"

        r_ask = client.post("/v1/ask", json={"question": "What is PMFBY?", "lang": "en"})
        assert r_ask.status_code == 200
        done = [p for ev, p in _parse_sse(r_ask.text) if ev == "done"][-1]
        assert done["degraded"] is True
        assert len(done["citations"]) >= 1


def test_drill_429_rate_limit_honors_retry_after_and_switches_ask_extractive(tmp_path: Path) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if "/models" in req.url.path:
            return httpx.Response(200, json={"data": []})
        return httpx.Response(
            429,
            headers={"Retry-After": "1"},
            json={"error": "rate limit exceeded"},
        )

    app = create_app(_settings(tmp_path), provider_transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        r_ask = client.post("/v1/ask", json={"question": "Tell me about KCC loan eligibility", "lang": "en"})
        assert r_ask.status_code == 200
        done = [p for ev, p in _parse_sse(r_ask.text) if ev == "done"][-1]
        assert done["degraded"] is True
        assert done["safety_category"] == "degraded_fallback"
        assert len(done["citations"]) >= 1

        r_tr = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("voice.wav", _tiny_wav_bytes(), "audio/wav")},
        )
        assert r_tr.status_code == 200
        assert r_tr.json()["fallback"] == "tiles"


def test_drill_empty_audio_corrupt_image_and_groq_down(tmp_path: Path) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if "groq.com" in str(req.url):
            return httpx.Response(503, json={"error": "service unavailable"})
        if "sarvam" in str(req.url) and "/translate" in req.url.path:
            return httpx.Response(200, json={"translated_text": "black soil kharif medium rain"})
        return httpx.Response(503, json={"error": "down"})

    app = create_app(_settings(tmp_path), provider_transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        # Empty audio -> clean 422 validation response (no 500)
        r_empty = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("empty.wav", b"", "audio/wav")},
            data={"lang": "en"},
        )
        assert r_empty.status_code == 422

        # Corrupt image -> clean manual fallback (no 500)
        r_corrupt = client.post(
            "/v1/soil-card/parse",
            files={"file": ("corrupt.jpg", b"not-a-valid-image-payload", "image/jpeg")},
            data={"lang": "en"},
        )
        assert r_corrupt.status_code == 200
        assert r_corrupt.json()["fallback"] == "manual"

        # Groq down -> /v1/understand degrades cleanly to deterministic synonyms
        r_und = client.post(
            "/v1/understand",
            json={"transcript": "black soil kharif medium rain", "lang": "en"},
        )
        assert r_und.status_code == 200
        u = r_und.json()
        assert u["soil"] == "black"
        assert u["season"] == "kharif"
        assert u["rain"] == "medium"

        # Groq down -> /v1/ask switches to extractive mode with cited chunks and no crash
        r_ask = client.post(
            "/v1/ask",
            json={"question": "What documents are needed for Soil Health Card?", "lang": "en"},
        )
        assert r_ask.status_code == 200
        done = [p for ev, p in _parse_sse(r_ask.text) if ev == "done"][-1]
        assert done["degraded"] is True
        assert done["grounded"] is True
        assert len(done["citations"]) >= 1
        assert "1800-180-1551" in done["answer"] or "scheme:" in done["answer"]

    assert sqlite3.connect(tmp_path / "drills.db").close() is None
