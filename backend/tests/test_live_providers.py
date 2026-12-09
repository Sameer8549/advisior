"""Live contract tests (pytest -m live) calling each configured provider once within budget."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.config import get_settings
from app.providers.registry import ProviderRegistry


class _LiveAck(BaseModel):
    answer: str


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_open_meteo_forecast() -> None:
    settings = get_settings()
    if settings.LIVE_TEST_BUDGET_OPEN_METEO < 1:
        pytest.skip("LIVE_TEST_BUDGET_OPEN_METEO is 0")
    registry = ProviderRegistry(settings, enforce_budgets=True)
    try:
        res = await registry.open_meteo.forecast(12.9716, 77.5946, forecast_days=2)
        assert res.provider == "open_meteo"
        assert res.fallback_used is False
        assert res.latency_ms > 0
        assert "precipitation_sum" in res.data.daily
    finally:
        await registry.aclose()


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_groq_models_and_structured() -> None:
    settings = get_settings()
    if not settings.GROQ_API_KEY.strip():
        pytest.skip("GROQ_API_KEY missing in backend/.env")
    if settings.LIVE_TEST_BUDGET_GROQ < 2:
        pytest.skip("LIVE_TEST_BUDGET_GROQ < 2")

    registry = ProviderRegistry(settings, enforce_budgets=True)
    try:
        missing = await registry.groq.validate_models()
        assert missing == [], f"Configured Groq models missing: {missing}"
        res = await registry.groq.structured(
            [{"role": "user", "content": "Reply with answer='ok'."}],
            _LiveAck,
            model=settings.GROQ_MODEL_FAST,
            max_tokens=64,
        )
        assert res.provider == "groq"
        assert isinstance(res.data.answer, str) and res.data.answer
    finally:
        await registry.aclose()


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_sarvam_translate() -> None:
    settings = get_settings()
    if not settings.SARVAM_API_KEY.strip():
        pytest.skip("SARVAM_API_KEY missing in backend/.env")
    if settings.LIVE_TEST_BUDGET_SARVAM < 1:
        pytest.skip("LIVE_TEST_BUDGET_SARVAM is 0")

    registry = ProviderRegistry(settings, enforce_budgets=True)
    try:
        res = await registry.sarvam.translate(
            "Good morning",
            source_language_code="en-IN",
            target_language_code="hi-IN",
        )
        assert res.provider == "sarvam"
        assert res.latency_ms > 0
        assert res.data.translated_text.strip()
    finally:
        await registry.aclose()


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_gnani_tts() -> None:
    settings = get_settings()
    if not settings.GNANI_API_KEY.strip():
        pytest.skip("GNANI_API_KEY missing in backend/.env")
    if settings.LIVE_TEST_BUDGET_GNANI < 1:
        pytest.skip("LIVE_TEST_BUDGET_GNANI is 0")

    registry = ProviderRegistry(settings, enforce_budgets=True)
    try:
        res = await registry.gnani.tts("नमस्ते", language="hi-IN")
        assert res.provider == "gnani"
        assert res.latency_ms > 0
        assert len(res.data.audio_bytes) > 100
    finally:
        await registry.aclose()


@pytest.mark.live
@pytest.mark.asyncio
async def test_live_agmarknet_prices() -> None:
    settings = get_settings()
    if not settings.DATA_GOV_IN_API_KEY.strip():
        pytest.skip("DATA_GOV_IN_API_KEY missing in backend/.env")
    if settings.LIVE_TEST_BUDGET_DATA_GOV_IN < 1:
        pytest.skip("LIVE_TEST_BUDGET_DATA_GOV_IN is 0")

    registry = ProviderRegistry(settings, enforce_budgets=True)
    try:
        res = await registry.agmarknet.fetch_prices(limit=1)
        assert res.provider == "agmarknet"
        assert res.latency_ms > 0
        assert isinstance(res.data.records, list)
    finally:
        await registry.aclose()
