"""Unit tests for async provider clients, resilience, redaction, and fallbacks."""

from __future__ import annotations

import io
import json
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.config import Settings, validate_startup_config
from app.main import create_app
from app.providers.agmarknet import AgmarknetClient
from app.providers.base import BaseProviderClient, ProviderError, parse_retry_after, redact_secrets
from app.providers.gnani import GnaniClient
from app.providers.groq import AllowedTool, GroqClient
from app.providers.openmeteo import OpenMeteoClient
from app.providers.registry import ProviderRegistry
from app.providers.sarvam import SarvamClient


def _test_settings(**overrides) -> Settings:
    base = {
        "SARVAM_API_KEY": "example-sarvam-placeholder-not-a-key",
        "GNANI_API_KEY": "example-gnani-placeholder-not-a-key",
        "GROQ_API_KEY": "example-groq-placeholder-not-a-key",
        "DATA_GOV_IN_API_KEY": "example-datagov-placeholder-not-a-key",
        "PROVIDER_TIMEOUT_SECONDS": 2.0,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


@pytest.mark.asyncio
async def test_retries_only_on_idempotent_calls() -> None:
    calls = {"get": 0, "post": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            calls["get"] += 1
            if calls["get"] < 2:
                return httpx.Response(503, text="busy")
            return httpx.Response(200, json={"ok": True})
        calls["post"] += 1
        return httpx.Response(503, text="busy")

    client = BaseProviderClient(
        base_url="https://example.test",
        api_key="key-1",
        max_retries=2,
        base_backoff_s=0.01,
        transport=httpx.MockTransport(handler),
    )
    try:
        payload, _ = await client.request_json("GET", "/ping", idempotent=True)
        assert payload == {"ok": True}
        assert calls["get"] == 2

        with pytest.raises(ProviderError) as exc_info:
            await client.request_json("POST", "/mutate", idempotent=False, json_body={"a": 1})
        assert exc_info.value.code == "http_error"
        assert calls["post"] == 1
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_honors_retry_after_on_429() -> None:
    assert parse_retry_after("1.5", max_seconds=10.0) == 1.5
    assert parse_retry_after("999", max_seconds=5.0) == 5.0

    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "0.02"}, text="too many")
        return httpx.Response(200, json={"ok": True})

    client = BaseProviderClient(
        base_url="https://example.test",
        api_key="key-1",
        max_retries=1,
        base_backoff_s=0.01,
        transport=httpx.MockTransport(handler),
    )
    try:
        data, _ = await client.request_json("GET", "/data", idempotent=True)
        assert data == {"ok": True}
        assert attempts == 2
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_timeout_5xx_circuit_breaker_and_malformed_json() -> None:
    hits = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal hits
        hits += 1
        if request.url.path == "/timeout":
            raise httpx.ReadTimeout("timed out")
        if request.url.path == "/badjson":
            return httpx.Response(200, text="not-json{{{")
        return httpx.Response(502, text="bad gateway")

    client = BaseProviderClient(
        base_url="https://example.test",
        api_key="key-1",
        max_retries=0,
        failure_threshold=2,
        recovery_timeout_s=30.0,
        transport=httpx.MockTransport(handler),
    )
    try:
        with pytest.raises(ProviderError) as err_timeout:
            await client.request_json("GET", "/timeout", idempotent=False)
        assert err_timeout.value.code == "timeout"

        with pytest.raises(ProviderError) as err_502:
            await client.request_json("GET", "/down", idempotent=False)
        assert err_502.value.status_code == 502
        assert client.breaker.state == "open"

        # Circuit open should reject without hitting transport
        before = hits
        with pytest.raises(ProviderError) as err_open:
            await client.request_json("GET", "/down", idempotent=False)
        assert err_open.value.code == "circuit_open"
        assert hits == before

        # Reset breaker and check malformed JSON
        client.breaker.record_success()
        with pytest.raises(ProviderError) as err_json:
            await client.request_json("GET", "/badjson", idempotent=False)
        assert err_json.value.code == "invalid_response"
    finally:
        await client.aclose()


def test_secret_redaction_and_missing_optional_keys() -> None:
    secrets = ["super-secret-groq", "super-secret-agm"]
    raw = "Error calling https://api.data.gov.in/x?api-key=super-secret-agm with Bearer super-secret-groq"
    redacted = redact_secrets(raw, secrets)
    assert "super-secret-agm" not in redacted
    assert "super-secret-groq" not in redacted
    assert "[REDACTED]" in redacted

    err = ProviderError(
        provider="agmarknet",
        code="http_error",
        message=raw,
        secrets=secrets,
    )
    assert "super-secret" not in str(err)
    assert "super-secret" not in json.dumps(err.to_dict())

    # Startup config validation warns on missing optional keys without crashing
    empty_settings = Settings(
        _env_file=None, SARVAM_API_KEY="", GNANI_API_KEY="", GROQ_API_KEY="", DATA_GOV_IN_API_KEY=""
    )
    warnings = validate_startup_config(empty_settings)
    assert len(warnings) == 5


@pytest.mark.asyncio
async def test_budget_limit_enforced() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    client = BaseProviderClient(
        base_url="https://example.test",
        api_key="key-1",
        budget_limit=1,
        transport=httpx.MockTransport(handler),
    )
    try:
        await client.request_json("GET", "/one", idempotent=False)
        with pytest.raises(ProviderError) as exc_info:
            await client.request_json("GET", "/two", idempotent=False)
        assert exc_info.value.code == "budget_exceeded"
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_groq_chat_stream_structured_tools_and_transcribe() -> None:
    class IntentOut(BaseModel):
        crop: str
        confidence: float

    class CropLookupArgs(BaseModel):
        crop_id: str

    seen_formats: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "openai/gpt-oss-120b"},
                        {"id": "openai/gpt-oss-20b"},
                        {"id": "whisper-large-v3-turbo"},
                        {"id": "openai/gpt-oss-safeguard-20b"},
                    ]
                },
            )
        if request.url.path.endswith("/audio/transcriptions"):
            return httpx.Response(200, json={"text": "namaste kisan", "language": "hi"})
        if request.url.path.endswith("/chat/completions"):
            body = json.loads(request.content.decode("utf-8"))
            if body.get("stream"):
                sse = (
                    'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\n'
                    'data: {"choices":[{"delta":{"content":"farmer"}}]}\n\n'
                    "data: [DONE]\n\n"
                )
                return httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"})
            if "response_format" in body:
                seen_formats.append(body["response_format"])
                return httpx.Response(
                    200,
                    json={
                        "model": body["model"],
                        "choices": [{"message": {"content": '{"crop":"tur","confidence":0.9}'}}],
                    },
                )
            if "tools" in body:
                has_tool_msg = any(m.get("role") == "tool" for m in body["messages"])
                if not has_tool_msg:
                    return httpx.Response(
                        200,
                        json={
                            "model": body["model"],
                            "choices": [
                                {
                                    "message": {
                                        "role": "assistant",
                                        "tool_calls": [
                                            {
                                                "id": "call_1",
                                                "type": "function",
                                                "function": {
                                                    "name": "lookup_crop",
                                                    "arguments": '{"crop_id":"tur"}',
                                                },
                                            }
                                        ],
                                    }
                                }
                            ],
                        },
                    )
                return httpx.Response(
                    200,
                    json={"model": body["model"], "choices": [{"message": {"content": "Tur suits kharif."}}]},
                )
            return httpx.Response(
                200,
                json={"model": body["model"], "choices": [{"message": {"content": "Grounded reply"}}]},
            )
        return httpx.Response(404)

    settings = _test_settings()
    groq = GroqClient(settings, transport=httpx.MockTransport(handler))
    try:
        missing = await groq.validate_models()
        assert missing == []

        chat_res = await groq.chat([{"role": "user", "content": "hi"}])
        assert chat_res.provider == "groq"
        assert chat_res.data.content == "Grounded reply"

        chunks = [c async for c in groq.chat_stream([{"role": "user", "content": "hi"}])]
        assert "".join(chunks) == "Hello farmer"

        # Strict json_schema for gpt-oss-20b
        res_strict = await groq.structured(
            [{"role": "user", "content": "tur"}], IntentOut, model="openai/gpt-oss-20b"
        )
        assert res_strict.data.crop == "tur"
        assert seen_formats[0]["type"] == "json_schema"
        assert seen_formats[0]["json_schema"]["strict"] is True

        # Fallback json_object + Pydantic for non-strict model
        res_obj = await groq.structured(
            [{"role": "user", "content": "tur"}], IntentOut, model="llama-3.1-8b-instant"
        )
        assert res_obj.data.crop == "tur"
        assert seen_formats[1]["type"] == "json_object"

        # Read-only allow-listed tool call
        registry = {
            "lookup_crop": AllowedTool(
                name="lookup_crop",
                description="Read-only crop lookup",
                args_schema=CropLookupArgs,
                fn=lambda args: {"crop": args.crop_id, "season": "kharif"},
                read_only=True,
            )
        }
        tool_res = await groq.chat_with_tools([{"role": "user", "content": "check tur"}], registry)
        assert "Tur suits kharif" in tool_res.data.content

        # Reject non-read-only tool
        bad_registry = {
            "mutate_db": AllowedTool(
                name="mutate_db",
                description="Mutating tool",
                args_schema=CropLookupArgs,
                fn=lambda args: {},
                read_only=False,
            )
        }
        with pytest.raises(ProviderError) as err_tool:
            await groq.chat_with_tools([{"role": "user", "content": "mutate"}], bad_registry)
        assert err_tool.value.code == "validation_error"

        stt_res = await groq.transcribe(b"RIFF....", filename="clip.wav", language="hi")
        assert stt_res.data.text == "namaste kisan"
    finally:
        await groq.aclose()


def test_groq_startup_warns_on_missing_model_and_ready_reports(tmp_path, caplog) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            # Omit GROQ_MODEL_GUARD intentionally
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "openai/gpt-oss-120b"},
                        {"id": "openai/gpt-oss-20b"},
                        {"id": "whisper-large-v3-turbo"},
                    ]
                },
            )
        if "open-meteo.com" in str(request.url):
            return httpx.Response(
                200, json={"latitude": 12.97, "longitude": 77.59, "current": {"temperature_2m": 24}}
            )
        return httpx.Response(200, json={"records": []})

    settings = _test_settings(
        DB_PATH=str(tmp_path / "ready.db"),
        SARVAM_API_KEY="",
        GNANI_API_KEY="",
        DATA_GOV_IN_API_KEY="",
    )
    app = create_app(settings, provider_transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        import time

        deadline = time.monotonic() + 3.0
        ready = client.get("/ready").json()
        while (
            time.monotonic() < deadline
            and ready.get("checks", {}).get("warmup", {}).get("provider_validation", {}).get("status")
            == "warming_up"
        ):
            time.sleep(0.05)
            ready = client.get("/ready").json()
        groq_info = ready["checks"]["groq_models"]
        assert groq_info["models_checked"] is True
        assert "openai/gpt-oss-safeguard-20b" in groq_info["missing_models"]
        assert ready["checks"]["provider_probes"]["groq"]["status"] == "degraded"
        assert any("openai/gpt-oss-safeguard-20b" in w for w in ready["checks"]["startup_warnings"])


@pytest.mark.asyncio
async def test_sarvam_gnani_openmeteo_agmarknet_and_fallbacks() -> None:
    import base64

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("result.md", "# Soil Health Card\nN: 240 kg/ha")
    zip_bytes = buf.getvalue()

    probe_calls = {"openmeteo": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "api.sarvam.ai" in url:
            if request.url.path == "/speech-to-text":
                return httpx.Response(200, json={"transcript": "rabi jowar", "language_code": "en-IN"})
            if request.url.path == "/text-to-speech":
                return httpx.Response(
                    200, json={"audios": [base64.b64encode(b"WAVDATA").decode()], "request_id": "r1"}
                )
            if request.url.path == "/translate":
                return httpx.Response(200, json={"translated_text": "नमस्ते"})
            if request.url.path == "/doc-ai/v1/job/parse":
                return httpx.Response(200, json={"job_id": "job-1", "job_state": "pending"})
            if request.url.path == "/doc-ai/v1/job/job-1/status":
                return httpx.Response(200, json={"job_id": "job-1", "job_state": "completed"})
            if request.url.path == "/doc-ai/v1/job/job-1/download-url":
                return httpx.Response(200, json={"url": "https://api.sarvam.ai/files/job-1.zip"})
            if request.url.path == "/files/job-1.zip":
                return httpx.Response(200, content=zip_bytes)
        if "api.vachana.ai" in url:
            if request.url.path == "/stt/v3":
                return httpx.Response(
                    200, json={"transcript": "gnani fallback", "detected_language_code": "hi-IN"}
                )
            if request.url.path == "/api/v1/tts/inference":
                return httpx.Response(200, content=b"GNANIWAV", headers={"content-type": "audio/wav"})
        if "open-meteo.com" in url:
            probe_calls["openmeteo"] += 1
            return httpx.Response(
                200,
                json={
                    "latitude": 12.97,
                    "longitude": 77.59,
                    "timezone": "Asia/Kolkata",
                    "current": {"temperature_2m": 26.5},
                    "daily": {"precipitation_sum": [2.0]},
                    "hourly": {"soil_moisture_0_to_1cm": [0.22]},
                },
            )
        if "api.data.gov.in" in url:
            return httpx.Response(
                200,
                json={
                    "total": 1,
                    "records": [
                        {
                            "state": "Karnataka",
                            "market": "Bengaluru",
                            "commodity": "Tur",
                            "modal_price": "7200",
                        }
                    ],
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    settings = _test_settings()
    sarvam = SarvamClient(settings, transport=transport)
    gnani = GnaniClient(settings, transport=transport)
    om = OpenMeteoClient(settings, transport=transport)
    agm = AgmarknetClient(settings, transport=transport)
    try:
        stt = await sarvam.stt(b"WAV")
        assert stt.data.transcript == "rabi jowar"
        tts = await sarvam.tts("hello")
        assert tts.data.audio_bytes == b"WAVDATA"
        tr = await sarvam.translate("hello")
        assert tr.data.translated_text == "नमस्ते"
        doc = await sarvam.parse_document(b"JPG", poll_interval_s=0.01)
        assert "N: 240 kg/ha" in doc.data.content

        g_stt = await gnani.stt(b"WAV")
        assert g_stt.data.transcript == "gnani fallback"
        g_tts = await gnani.tts("namaste")
        assert g_tts.data.audio_bytes == b"GNANIWAV"

        # 60s probe caching
        p1 = await om.health_probe()
        p2 = await om.health_probe()
        assert p1.ok is True and p2.ok is True
        assert probe_calls["openmeteo"] == 1

        fc = await om.forecast(12.97, 77.59)
        assert fc.data.timezone == "Asia/Kolkata"

        prices = await agm.fetch_prices(commodity="Tur")
        assert prices.data.records[0].modal_price == "7200"
    finally:
        await sarvam.aclose()
        await gnani.aclose()
        await om.aclose()
        await agm.aclose()

    # Fallback test: Sarvam fails with 503 -> Gnani succeeds with fallback_used=True
    def fallback_handler(request: httpx.Request) -> httpx.Response:
        if "api.sarvam.ai" in str(request.url):
            return httpx.Response(503, text="sarvam down")
        if "api.vachana.ai" in str(request.url):
            return httpx.Response(200, json={"transcript": "fallback worked"})
        return httpx.Response(404)

    reg = ProviderRegistry(settings, transport=httpx.MockTransport(fallback_handler))
    try:
        fb_res = await reg.stt_with_fallback(b"WAV")
        assert fb_res.provider == "gnani"
        assert fb_res.fallback_used is True
        assert fb_res.data["transcript"] == "fallback worked"
    finally:
        await reg.aclose()
