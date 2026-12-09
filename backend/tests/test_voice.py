"""Unit tests for /v1/voice/transcribe, /v1/voice/speak, and /v1/understand."""

from __future__ import annotations

import base64
import io
import json
import logging
import wave
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _make_wav_bytes(duration_s: float = 0.5, sample_rate: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * int(duration_s * sample_rate))
    return buf.getvalue()


def _voice_client(
    tmp_path: Path,
    handler,
    **settings_overrides,
) -> TestClient:
    cfg = Settings(
        _env_file=None,
        DB_PATH=str(tmp_path / "voice.db"),
        SARVAM_API_KEY="sarvam-k",
        GNANI_API_KEY="gnani-k",
        GROQ_API_KEY="groq-k",
        **settings_overrides,
    )
    app = create_app(cfg, provider_transport=httpx.MockTransport(handler))
    return TestClient(app)


def test_transcribe_fallback_chain_sarvam_gnani_groq_tiles(tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.INFO, logger="advisior.access")
    wav = _make_wav_bytes(0.4)

    # 1. Sarvam succeeds
    def h_sarvam(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        if req.url.path == "/speech-to-text":
            return httpx.Response(200, json={"transcript": "black soil kharif", "language_code": "en-IN"})
        return httpx.Response(404)

    with _voice_client(tmp_path, h_sarvam) as client:
        r = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("a.wav", wav, "audio/wav")},
            data={"lang": "en"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["provider"] == "sarvam"
        assert body["fallback_used"] is False
        assert body["low_confidence"] is False
        assert body["transcript"] == "black soil kharif"

    # Privacy: transcript never appears in access logs
    for rec in caplog.records:
        assert "black soil kharif" not in rec.message

    # 2. Sarvam times out -> Gnani succeeds
    def h_gnani(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        if "api.sarvam.ai" in str(req.url):
            raise httpx.ReadTimeout("sarvam timeout")
        if "api.vachana.ai" in str(req.url) and req.url.path == "/stt/v3":
            return httpx.Response(200, json={"transcript": "kali mitti"})
        return httpx.Response(404)

    with _voice_client(tmp_path, h_gnani) as client:
        r = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("a.wav", wav, "audio/wav")},
            data={"lang": "hi"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["provider"] == "gnani"
        assert body["fallback_used"] is True
        assert body["low_confidence"] is False

    # 3. Sarvam & Gnani fail -> Groq Whisper succeeds with low_confidence=True
    def h_groq(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        if "api.sarvam.ai" in str(req.url):
            return httpx.Response(503, text="down")
        if "api.vachana.ai" in str(req.url):
            return httpx.Response(415, text="unsupported webm format")
        if req.url.path.endswith("/audio/transcriptions"):
            return httpx.Response(200, json={"text": "red soil"})
        return httpx.Response(404)

    with _voice_client(tmp_path, h_groq) as client:
        r = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("a.webm", wav, "audio/webm")},
            data={"lang": "en"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["provider"] == "groq"
        assert body["fallback_used"] is True
        assert body["low_confidence"] is True

    # 4. All 3 fail -> {fallback: "tiles"}
    def h_none(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        if "api.vachana.ai" in str(req.url):
            return httpx.Response(415, text="unsupported format")
        return httpx.Response(503, text="unavailable")

    with _voice_client(tmp_path, h_none) as client:
        r = client.post(
            "/v1/voice/transcribe",
            files={"audio": ("a.webm", wav, "audio/webm")},
            data={"lang": "kn"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["fallback"] == "tiles"
        assert body["format_rejected"] is True


def test_transcribe_enforces_15s_and_2mb_limits(tmp_path: Path) -> None:
    def h_ok(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": []})

    with _voice_client(tmp_path, h_ok) as client:
        # > 15s WAV rejected with 422
        long_wav = _make_wav_bytes(16.0, sample_rate=1000)
        r_long = client.post("/v1/voice/transcribe", files={"audio": ("long.wav", long_wav, "audio/wav")})
        assert r_long.status_code == 422

        # > 2 MB rejected with 413
        big_bytes = b"0" * (2 * 1024 * 1024 + 100)
        r_big = client.post("/v1/voice/transcribe", files={"audio": ("big.webm", big_bytes, "audio/webm")})
        assert r_big.status_code == 413


def test_speak_fallback_and_disk_cache(tmp_path: Path, monkeypatch) -> None:
    from app.services import voice as voice_svc

    cache_dir = tmp_path / "tts_cache"
    monkeypatch.setattr(voice_svc, "TTS_CACHE_DIR", cache_dir)

    tts_calls = 0

    def h_tts(req: httpx.Request) -> httpx.Response:
        nonlocal tts_calls
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        if req.url.path == "/text-to-speech":
            tts_calls += 1
            return httpx.Response(200, json={"audios": [base64.b64encode(b"SARVAMWAV").decode()]})
        return httpx.Response(404)

    with _voice_client(tmp_path, h_tts) as client:
        r1 = client.post("/v1/voice/speak", json={"text": "Namaste", "lang": "hi"})
        assert r1.status_code == 200
        assert r1.json()["provider"] == "sarvam"
        assert r1.json()["cached"] is False
        assert tts_calls == 1

        # Second call hits disk cache without calling Sarvam
        r2 = client.post("/v1/voice/speak", json={"text": "Namaste", "lang": "hi"})
        assert r2.status_code == 200
        assert r2.json()["cached"] is True
        assert tts_calls == 1

    # Gnani fallback when Sarvam fails; browser fallback when both fail
    cache_dir2 = tmp_path / "tts_cache2"
    monkeypatch.setattr(voice_svc, "TTS_CACHE_DIR", cache_dir2)

    def h_gnani_tts(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        if "api.sarvam.ai" in str(req.url):
            return httpx.Response(503, text="down")
        if req.url.path == "/api/v1/tts/inference":
            return httpx.Response(200, content=b"GNANIWAV", headers={"content-type": "audio/wav"})
        return httpx.Response(404)

    with _voice_client(tmp_path, h_gnani_tts) as client:
        rg = client.post("/v1/voice/speak", json={"text": "Hello", "lang": "kn"})
        assert rg.status_code == 200
        assert rg.json()["provider"] == "gnani"
        assert rg.json()["fallback_used"] is True

    cache_dir3 = tmp_path / "tts_cache3"
    monkeypatch.setattr(voice_svc, "TTS_CACHE_DIR", cache_dir3)

    def h_all_down(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        return httpx.Response(503, text="down")

    with _voice_client(tmp_path, h_all_down) as client:
        rb = client.post("/v1/voice/speak", json={"text": "Hello", "lang": "te"})
        assert rb.status_code == 200
        assert rb.json()["fallback"] == "browser"


def test_understand_disagreement_and_confirmation_gating(tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.INFO, logger="advisior.access")

    def h_disagree(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": []})
        if req.url.path == "/translate":
            return httpx.Response(200, json={"translated_text": "regur soil kharif medium rain borewell"})
        if req.url.path.endswith("/chat/completions"):
            # LLM disagrees on soil ('red' vs synonym 'black')
            return httpx.Response(
                200,
                json={
                    "model": "openai/gpt-oss-20b",
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "soil": "red",
                                        "season": "kharif",
                                        "rain": "medium",
                                        "water": "borewell",
                                        "unknown_fields": [],
                                        "confidence": 0.92,
                                    }
                                )
                            }
                        }
                    ],
                },
            )
        return httpx.Response(404)

    with _voice_client(tmp_path, h_disagree) as client:
        r = client.post(
            "/v1/understand",
            json={"transcript": "ನಮ್ಮದು ಕಪ್ಪು ಮಣ್ಣು ಮುಂಗಾರು ಮಧ್ಯಮ ಮಳೆ ಬೋರ್‌ವೆಲ್", "lang": "kn"},
        )
        assert r.status_code == 200
        body = r.json()
        assert "soil" in body["disagreements"]
        assert body["needs_confirmation"] is True
        assert body["soil"] == "black"

    for rec in caplog.records:
        assert "ಕಪ್ಪು ಮಣ್ಣು" not in rec.message
