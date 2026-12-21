"""Provider registry managing shared clients, startup checks, cached probes, and fallbacks."""

from __future__ import annotations

import asyncio
import logging

import httpx

from app.config import Settings, validate_startup_config
from app.providers.agmarknet import AgmarknetClient
from app.providers.base import ProbeResult, ProviderError, ProviderResult
from app.providers.gnani import GnaniClient
from app.providers.groq import GroqClient
from app.providers.openmeteo import OpenMeteoClient
from app.providers.sarvam import SarvamClient

logger = logging.getLogger("advisior.providers.registry")


class ProviderRegistry:
    """Lifecycle-managed bundle of all external provider clients."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        enforce_budgets: bool = False,
    ) -> None:
        self.settings = settings
        self.startup_warnings: list[str] = []

        def _cap(live_val: int, daily_val: int) -> int | None:
            if enforce_budgets:
                return min(live_val, daily_val) if daily_val > 0 else live_val
            return daily_val if daily_val > 0 else None

        self.sarvam = SarvamClient(
            settings,
            transport=transport,
            budget_limit=_cap(settings.LIVE_TEST_BUDGET_SARVAM, settings.DAILY_BUDGET_SARVAM),
        )
        self.gnani = GnaniClient(
            settings,
            transport=transport,
            budget_limit=_cap(settings.LIVE_TEST_BUDGET_GNANI, settings.DAILY_BUDGET_GNANI),
        )
        self.groq = GroqClient(
            settings,
            transport=transport,
            budget_limit=_cap(settings.LIVE_TEST_BUDGET_GROQ, settings.DAILY_BUDGET_GROQ),
        )
        self.open_meteo = OpenMeteoClient(
            settings,
            transport=transport,
            budget_limit=settings.LIVE_TEST_BUDGET_OPEN_METEO if enforce_budgets else None,
        )
        self.agmarknet = AgmarknetClient(
            settings,
            transport=transport,
            budget_limit=_cap(settings.LIVE_TEST_BUDGET_DATA_GOV_IN, settings.DAILY_BUDGET_DATA_GOV_IN),
        )
        # Enable UTC-day rolling reset on runtime daily budgets (counts reset on cold start).
        for client in (self.sarvam, self.gnani, self.groq, self.agmarknet):
            client.budget.daily_reset = not enforce_budgets
            client.budget.provider_name = client.provider_name

    def all_clients(self) -> dict[str, object]:
        return {
            "sarvam": self.sarvam,
            "gnani": self.gnani,
            "groq": self.groq,
            "open_meteo": self.open_meteo,
            "agmarknet": self.agmarknet,
        }

    async def startup_validate(self) -> list[str]:
        """Validate optional keys and Groq configured models at startup without crashing."""
        warnings = validate_startup_config(self.settings)
        if self.groq.configured:
            try:
                missing = await self.groq.validate_models()
                for m in missing:
                    warnings.append(f"Groq configured model ID missing at /openai/v1/models: {m}")
            except ProviderError as exc:
                msg = f"Groq startup model check failed: {exc.message}"
                logger.warning(msg)
                warnings.append(msg)
        self.startup_warnings = warnings
        return warnings

    async def probe_all(self, *, force: bool = False) -> dict[str, ProbeResult]:
        """Run 60s-cached health probes across all providers concurrently."""
        names = ["sarvam", "gnani", "groq", "open_meteo", "agmarknet"]
        clients = [self.sarvam, self.gnani, self.groq, self.open_meteo, self.agmarknet]
        probes = await asyncio.gather(*(c.health_probe(force=force) for c in clients))
        return dict(zip(names, probes, strict=True))

    async def aclose(self) -> None:
        await asyncio.gather(
            self.sarvam.aclose(),
            self.gnani.aclose(),
            self.groq.aclose(),
            self.open_meteo.aclose(),
            self.agmarknet.aclose(),
        )

    async def stt_with_fallback(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.wav",
        language_code: str | None = None,
    ) -> ProviderResult[dict[str, str | None]]:
        """Transcribe via Sarvam -> Gnani -> Groq Whisper, setting fallback_used on failover."""
        errors: list[ProviderError] = []

        if self.sarvam.configured:
            try:
                res = await self.sarvam.stt(audio_bytes, filename=filename, language_code=language_code)
                return ProviderResult(
                    provider="sarvam",
                    data={"transcript": res.data.transcript, "language_code": res.data.language_code},
                    latency_ms=res.latency_ms,
                    fallback_used=False,
                )
            except ProviderError as exc:
                errors.append(exc)

        if self.gnani.configured:
            try:
                res_g = await self.gnani.stt(
                    audio_bytes,
                    filename=filename,
                    language_code=language_code or "indic-auto",
                )
                return ProviderResult(
                    provider="gnani",
                    data={
                        "transcript": res_g.data.transcript,
                        "language_code": res_g.data.detected_language_code,
                    },
                    latency_ms=res_g.latency_ms,
                    fallback_used=True,
                )
            except ProviderError as exc:
                errors.append(exc)

        if self.groq.configured:
            try:
                lang_short = (
                    language_code.split("-")[0] if language_code and "-" in language_code else language_code
                )
                res_q = await self.groq.transcribe(audio_bytes, filename=filename, language=lang_short)
                return ProviderResult(
                    provider="groq",
                    data={"transcript": res_q.data.text, "language_code": res_q.data.language},
                    latency_ms=res_q.latency_ms,
                    fallback_used=True,
                )
            except ProviderError as exc:
                errors.append(exc)

        if errors:
            raise errors[-1]
        raise ProviderError(
            provider="stt",
            code="unconfigured",
            message="No STT provider is configured.",
        )

    async def tts_with_fallback(
        self,
        text: str,
        *,
        language_code: str = "hi-IN",
    ) -> ProviderResult[dict[str, object]]:
        """Synthesize speech via Sarvam -> Gnani, setting fallback_used on failover."""
        errors: list[ProviderError] = []

        if self.sarvam.configured:
            try:
                res = await self.sarvam.tts(text, language_code=language_code)
                return ProviderResult(
                    provider="sarvam",
                    data={"audio_bytes": res.data.audio_bytes, "content_type": res.data.content_type},
                    latency_ms=res.latency_ms,
                    fallback_used=False,
                )
            except ProviderError as exc:
                errors.append(exc)

        if self.gnani.configured:
            try:
                res_g = await self.gnani.tts(text, language=language_code)
                return ProviderResult(
                    provider="gnani",
                    data={"audio_bytes": res_g.data.audio_bytes, "content_type": res_g.data.content_type},
                    latency_ms=res_g.latency_ms,
                    fallback_used=True,
                )
            except ProviderError as exc:
                errors.append(exc)

        if errors:
            raise errors[-1]
        raise ProviderError(
            provider="tts",
            code="unconfigured",
            message="No TTS provider is configured.",
        )
