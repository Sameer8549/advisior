"""Gnani AI (Vachana) async REST client for STT and TTS."""

from __future__ import annotations

import time
from typing import Any

import httpx
from pydantic import BaseModel

from app.config import Settings
from app.providers.base import BaseProviderClient, ProbeResult, ProviderError, ProviderResult


class GnaniSttData(BaseModel):
    transcript: str
    detected_language_code: str | None = None
    request_id: str | None = None


class GnaniTtsData(BaseModel):
    audio_bytes: bytes
    content_type: str = "audio/wav"


class GnaniClient(BaseProviderClient):
    """Async REST client for Gnani Vachana STT/TTS."""

    provider_name = "gnani"

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        budget_limit: int | None = None,
    ) -> None:
        super().__init__(
            base_url=settings.GNANI_BASE_URL,
            api_key=settings.GNANI_API_KEY,
            secrets=settings.secret_values(),
            timeout_s=settings.PROVIDER_TIMEOUT_SECONDS,
            max_concurrency=4,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            transport=transport,
        )
        self.settings = settings

    def _auth_headers(self) -> dict[str, str]:
        return {"X-API-Key-ID": self.api_key}

    async def stt(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "clip.wav",
        content_type: str = "audio/wav",
        language_code: str = "indic-auto",
        model: str | None = None,
    ) -> ProviderResult[GnaniSttData]:
        """Transcribe audio via POST /stt/v3."""
        payload, latency_ms = await self.request_json(
            "POST",
            "/stt/v3",
            idempotent=False,
            data={
                "model": model or self.settings.GNANI_STT_MODEL,
                "language_code": language_code,
            },
            files={"audio_file": (filename, audio_bytes, content_type)},
        )
        transcript = payload.get("transcript")
        if not isinstance(transcript, str):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Gnani STT response missing 'transcript'.",
                secrets=self._secrets,
            )
        return ProviderResult(
            provider=self.provider_name,
            data=GnaniSttData(
                transcript=transcript,
                detected_language_code=payload.get("detected_language_code"),
                request_id=payload.get("request_id"),
            ),
            latency_ms=latency_ms,
        )

    async def tts(
        self,
        text: str,
        *,
        language: str = "hi-IN",
        voice: str | None = None,
        model: str | None = None,
        sample_rate: int = 24000,
        container: str = "wav",
        encoding: str = "linear_pcm",
    ) -> ProviderResult[GnaniTtsData]:
        """Synthesize speech via POST /api/v1/tts/inference."""
        body: dict[str, Any] = {
            "text": text,
            "voice": voice or self.settings.GNANI_TTS_VOICE,
            "model": model or self.settings.GNANI_TTS_MODEL,
            "language": language,
            "audio_config": {
                "sample_rate": sample_rate,
                "encoding": encoding,
                "container": container,
            },
        }
        resp, latency_ms = await self.request_raw(
            "POST",
            "/api/v1/tts/inference",
            idempotent=False,
            headers={"Content-Type": "application/json"},
            json_body=body,
        )
        if not resp.content:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Gnani TTS returned empty audio body.",
                secrets=self._secrets,
            )
        return ProviderResult(
            provider=self.provider_name,
            data=GnaniTtsData(
                audio_bytes=resp.content,
                content_type=resp.headers.get("content-type", f"audio/{container}"),
            ),
            latency_ms=latency_ms,
        )

    async def _probe(self) -> ProbeResult:
        if not self.configured:
            return ProbeResult(
                provider=self.provider_name,
                configured=False,
                ok=False,
                status="unconfigured",
                detail="GNANI_API_KEY not set",
            )
        start = time.monotonic()
        try:
            client = self._get_client()
            resp = await client.get("/stt/v3", headers=self._auth_headers())
            latency = round((time.monotonic() - start) * 1000.0, 2)
            if resp.status_code in (401, 403):
                return ProbeResult(
                    provider=self.provider_name,
                    configured=True,
                    ok=False,
                    status="unavailable",
                    latency_ms=latency,
                    detail=f"Authentication rejected ({resp.status_code})",
                )
            if resp.status_code >= 500:
                return ProbeResult(
                    provider=self.provider_name,
                    configured=True,
                    ok=False,
                    status="unavailable",
                    latency_ms=latency,
                    detail=f"Upstream error ({resp.status_code})",
                )
            return ProbeResult(
                provider=self.provider_name,
                configured=True,
                ok=True,
                status="ok",
                latency_ms=latency,
                detail="Vachana endpoint reachable",
            )
        except httpx.HTTPError as exc:
            latency = round((time.monotonic() - start) * 1000.0, 2)
            return ProbeResult(
                provider=self.provider_name,
                configured=True,
                ok=False,
                status="unavailable",
                latency_ms=latency,
                detail=f"Reachability error: {exc}",
            )
