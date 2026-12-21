"""Sarvam AI async client: STT (Saaras), TTS (Bulbul + HTTP streaming), Translate, and Document AI Vision."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import time
import zipfile
from collections.abc import AsyncIterator
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.config import Settings
from app.providers.base import BaseProviderClient, ProbeResult, ProviderError, ProviderResult


class SarvamSttData(BaseModel):
    transcript: str
    language_code: str | None = None
    request_id: str | None = None


class SarvamTtsData(BaseModel):
    audio_bytes: bytes
    content_type: str = "audio/wav"
    request_id: str | None = None


class SarvamTranslateData(BaseModel):
    translated_text: str
    source_language_code: str | None = None
    target_language_code: str | None = None


class SarvamDocumentData(BaseModel):
    job_id: str
    status: str
    output_format: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class SarvamClient(BaseProviderClient):
    """Async REST + streaming client for Sarvam AI APIs."""

    provider_name = "sarvam"

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        budget_limit: int | None = None,
    ) -> None:
        super().__init__(
            base_url=settings.SARVAM_BASE_URL,
            api_key=settings.SARVAM_API_KEY,
            secrets=settings.secret_values(),
            timeout_s=settings.PROVIDER_TIMEOUT_SECONDS,
            max_concurrency=4,
            probe_ttl_s=settings.PROVIDER_PROBE_TTL_SECONDS,
            budget_limit=budget_limit,
            transport=transport,
        )
        self.settings = settings

    def _auth_headers(self) -> dict[str, str]:
        return {"api-subscription-key": self.api_key}

    def _headers(self) -> dict[str, str]:
        return {}

    def realtime_stt_ws_spec(
        self,
        *,
        language_code: str | None = None,
        mode: str = "transcribe",
        model: str | None = None,
    ) -> dict[str, Any]:
        """Return Sarvam Realtime Streaming STT WebSocket endpoint spec (never exposes key value)."""
        ws_base = self.base_url.replace("https://", "wss://").replace("http://", "ws://")
        params: dict[str, str] = {
            "model": model or self.settings.SARVAM_STT_MODEL,
            "mode": mode,
        }
        if language_code:
            params["language-code"] = language_code
        return {
            "url": f"{ws_base}/speech-to-text-realtime/ws",
            "auth_header": "api-subscription-key",
            "params": params,
        }

    async def stt(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.wav",
        content_type: str = "audio/wav",
        language_code: str | None = None,
        mode: str = "transcribe",
        model: str | None = None,
        keyterms: list[str] | None = None,
    ) -> ProviderResult[SarvamSttData]:
        """Transcribe short audio (<=30s) via POST /speech-to-text (Saaras)."""
        form_data: dict[str, Any] = {
            "model": model or self.settings.SARVAM_STT_MODEL,
            "mode": mode,
        }
        if language_code:
            form_data["language_code"] = language_code
        if keyterms:
            form_data["keyterms"] = json.dumps(keyterms[:50])

        payload, latency_ms = await self.request_json(
            "POST",
            "/speech-to-text",
            idempotent=False,
            headers=self._headers(),
            data=form_data,
            files={"file": (filename, audio_bytes, content_type)},
        )
        transcript = payload.get("transcript")
        if not isinstance(transcript, str):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Sarvam STT response missing 'transcript'.",
                secrets=self._secrets,
            )
        return ProviderResult(
            provider=self.provider_name,
            data=SarvamSttData(
                transcript=transcript,
                language_code=payload.get("language_code"),
                request_id=payload.get("request_id"),
            ),
            latency_ms=latency_ms,
        )

    async def tts(
        self,
        text: str,
        *,
        language_code: str = "hi-IN",
        speaker: str | None = None,
        model: str | None = None,
        output_audio_codec: str | None = None,
        speech_sample_rate: int | None = None,
        timeout_s: float | None = None,
    ) -> ProviderResult[SarvamTtsData]:
        """Synthesize speech via POST /text-to-speech (Bulbul)."""
        if output_audio_codec == "opus" and speech_sample_rate not in {8000, 16000, 24000, 48000}:
            raise ValueError(
                "Sarvam TTS output_audio_codec='opus' requires speech_sample_rate "
                "in {8000, 16000, 24000, 48000}."
            )
        body: dict[str, Any] = {
            "text": text,
            "language_code": language_code,
            "model": model or self.settings.SARVAM_TTS_MODEL,
            "speaker": speaker or self.settings.SARVAM_TTS_SPEAKER,
        }
        if output_audio_codec is not None:
            body["output_audio_codec"] = output_audio_codec
        if speech_sample_rate is not None:
            body["speech_sample_rate"] = speech_sample_rate
        payload, latency_ms = await self.request_json(
            "POST",
            "/text-to-speech",
            idempotent=False,
            headers=self._headers(),
            json_body=body,
            timeout_s=timeout_s,
        )
        audios = payload.get("audios")
        if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Sarvam TTS response missing base64 'audios' list.",
                secrets=self._secrets,
            )
        try:
            raw_audio = base64.b64decode(audios[0], validate=True)
        except ValueError as exc:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message=f"Invalid base64 audio from Sarvam TTS: {exc}",
                secrets=self._secrets,
            ) from exc

        return ProviderResult(
            provider=self.provider_name,
            data=SarvamTtsData(
                audio_bytes=raw_audio,
                content_type="audio/wav",
                request_id=payload.get("request_id"),
            ),
            latency_ms=latency_ms,
        )

    async def tts_stream(
        self,
        text: str,
        *,
        language_code: str = "hi-IN",
        speaker: str | None = None,
        model: str | None = None,
        output_audio_codec: str = "mp3",
    ) -> AsyncIterator[bytes]:
        """Stream synthesized audio chunks via POST /text-to-speech/stream."""
        if not self.configured:
            raise ProviderError(
                provider=self.provider_name,
                code="unconfigured",
                message="sarvam API key is not configured.",
                secrets=self._secrets,
            )
        if not self.breaker.allow_request():
            raise ProviderError(
                provider=self.provider_name,
                code="circuit_open",
                message="sarvam circuit breaker is open.",
                retryable=True,
                secrets=self._secrets,
            )
        if not self.budget.consume():
            raise ProviderError(
                provider=self.provider_name,
                code="budget_exceeded",
                message="sarvam request budget exceeded.",
                secrets=self._secrets,
            )

        client = self._get_client()
        async with self._semaphore:
            async with client.stream(
                "POST",
                "/text-to-speech/stream",
                headers=self._auth_headers(),
                json={
                    "text": text,
                    "language_code": language_code,
                    "model": model or self.settings.SARVAM_TTS_MODEL,
                    "speaker": speaker or self.settings.SARVAM_TTS_SPEAKER,
                    "output_audio_codec": output_audio_codec,
                },
            ) as resp:
                if resp.status_code >= 400:
                    if resp.status_code == 429 or resp.status_code >= 500:
                        self.breaker.record_failure()
                    raise ProviderError(
                        provider=self.provider_name,
                        code="rate_limited" if resp.status_code == 429 else "http_error",
                        status_code=resp.status_code,
                        message=f"Sarvam TTS stream failed with HTTP {resp.status_code}.",
                        secrets=self._secrets,
                    )
                self.breaker.record_success()
                async for chunk in resp.aiter_bytes():
                    if chunk:
                        yield chunk

    async def translate(
        self,
        text: str,
        *,
        source_language_code: str = "en-IN",
        target_language_code: str = "hi-IN",
        model: str | None = None,
        mode: str | None = None,
    ) -> ProviderResult[SarvamTranslateData]:
        """Translate text via POST /translate (Mayura / Sarvam-Translate)."""
        body: dict[str, Any] = {
            "input": text,
            "source_language_code": source_language_code,
            "target_language_code": target_language_code,
            "model": model or self.settings.SARVAM_TRANSLATE_MODEL,
        }
        if mode:
            body["mode"] = mode

        payload, latency_ms = await self.request_json(
            "POST",
            "/translate",
            idempotent=False,
            headers=self._headers(),
            json_body=body,
        )
        translated = payload.get("translated_text")
        if not isinstance(translated, str):
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Sarvam translate response missing 'translated_text'.",
                secrets=self._secrets,
            )
        return ProviderResult(
            provider=self.provider_name,
            data=SarvamTranslateData(
                translated_text=translated,
                source_language_code=payload.get("source_language_code") or source_language_code,
                target_language_code=target_language_code,
            ),
            latency_ms=latency_ms,
        )

    async def parse_document(
        self,
        file_bytes: bytes,
        *,
        filename: str = "soil_card.jpg",
        content_type: str = "image/jpeg",
        language: str = "en-IN",
        output_format: str = "md",
        poll_interval_s: float = 1.0,
        max_polls: int = 30,
    ) -> ProviderResult[SarvamDocumentData]:
        """Parse an image/PDF transiently via Sarvam Document AI (/doc-ai/v1/job/parse)."""
        if output_format not in {"md", "html", "json"}:
            raise ProviderError(
                provider=self.provider_name,
                code="validation_error",
                message="Sarvam Document AI output_format must be 'md', 'html', or 'json'.",
                secrets=self._secrets,
            )

        start_total = time.monotonic()
        submit_payload, _ = await self.request_json(
            "POST",
            "/doc-ai/v1/job/parse",
            idempotent=False,
            headers=self._headers(),
            data={"language": language, "output_format": output_format},
            files={"file": (filename, file_bytes, content_type)},
            timeout_s=15.0,
        )
        job_id = submit_payload.get("job_id")
        if not isinstance(job_id, str) or not job_id:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Sarvam Document AI submit response missing 'job_id'.",
                secrets=self._secrets,
            )

        terminal_states = {"completed", "partially_completed", "failed", "rejected"}
        job_state = str(submit_payload.get("job_state") or submit_payload.get("status") or "pending")
        for _ in range(max_polls):
            if job_state in terminal_states:
                break
            await asyncio.sleep(poll_interval_s)
            status_payload, _ = await self.request_json(
                "GET",
                f"/doc-ai/v1/job/{job_id}/status",
                idempotent=True,
                headers=self._headers(),
            )
            job_state = str(status_payload.get("job_state") or status_payload.get("status") or "")

        if job_state not in {"completed", "partially_completed"}:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message=f"Sarvam Document AI job {job_id} ended in state {job_state!r}.",
                secrets=self._secrets,
            )

        dl_payload, _ = await self.request_json(
            "GET",
            f"/doc-ai/v1/job/{job_id}/download-url",
            idempotent=True,
            headers=self._headers(),
        )
        download_url = dl_payload.get("url")
        if not isinstance(download_url, str) or not download_url:
            raise ProviderError(
                provider=self.provider_name,
                code="invalid_response",
                message="Sarvam Document AI download-url missing 'url'.",
                secrets=self._secrets,
            )

        zip_resp, _ = await self.request_raw(
            "GET",
            download_url,
            idempotent=True,
            require_auth=False,
        )
        content_text = _extract_primary_from_zip(zip_resp.content, output_format)
        total_ms = round((time.monotonic() - start_total) * 1000.0, 2)
        return ProviderResult(
            provider=self.provider_name,
            data=SarvamDocumentData(
                job_id=job_id,
                status=job_state,
                output_format=output_format,
                content=content_text,
            ),
            latency_ms=total_ms,
        )

    async def _probe(self) -> ProbeResult:
        if not self.configured:
            return ProbeResult(
                provider=self.provider_name,
                configured=False,
                ok=False,
                status="unconfigured",
                detail="SARVAM_API_KEY not set",
            )
        # Lightweight auth check against a non-billing doc-ai job lookup
        start = time.monotonic()
        try:
            client = self._get_client()
            resp = await client.get(
                "/doc-ai/v1/job/00000000-0000-0000-0000-000000000000/status",
                headers=self._auth_headers(),
            )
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
                detail="API reachable and subscription key accepted",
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


def _extract_primary_from_zip(raw_zip: bytes, output_format: str) -> str:
    """Extract primary parsed document text in memory (never written to disk)."""
    suffix = f".{output_format}"
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
        names = zf.namelist()
        preferred = [n for n in names if n.lower().endswith(suffix)]
        target = preferred[0] if preferred else (names[0] if names else "")
        if not target:
            raise ProviderError(
                provider="sarvam",
                code="invalid_response",
                message="Sarvam Document AI ZIP archive was empty.",
            )
        return zf.read(target).decode("utf-8", errors="replace")
