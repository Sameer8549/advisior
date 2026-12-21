"""Voice endpoints under /v1: transcribe, speak, and understand."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import StreamingResponse

from app.config import get_settings
from app.providers.base import ProviderError
from app.schemas import (
    LangCode,
    VoiceSpeakRequest,
    VoiceSpeakResponse,
    VoiceTranscribeResponse,
    VoiceUnderstandRequest,
    VoiceUnderstandResponse,
)
from app.services.voice import speak_stream_chunks, speak_voice, transcribe_voice, understand_transcript

router = APIRouter(prefix="/v1", tags=["voice"])


@router.post("/voice/transcribe", response_model=VoiceTranscribeResponse)
async def voice_transcribe(
    request: Request,
    audio: Annotated[UploadFile, File(...)],
    lang: Annotated[LangCode | None, Form()] = None,
    duration_s: Annotated[float | None, Form()] = None,
) -> VoiceTranscribeResponse:
    """Transcribe transient audio (<=15s, <=2MB) via Sarvam -> Gnani -> Groq Whisper -> tiles."""
    audio_bytes = await audio.read()
    registry = request.app.state.providers
    req_id = str(getattr(request.state, "request_id", None) or "") or None
    return await transcribe_voice(
        audio_bytes,
        filename=audio.filename or "audio.webm",
        content_type=audio.content_type,
        lang=lang,
        declared_duration_s=duration_s,
        registry=registry,
        request_id=req_id,
    )


@router.post("/voice/speak", response_model=VoiceSpeakResponse)
async def voice_speak(payload: VoiceSpeakRequest, request: Request):
    """Synthesize speech via Sarvam -> Gnani -> browser fallback (optional temp cache, streamable)."""
    registry = request.app.state.providers
    settings = getattr(request.app.state, "settings", None) or get_settings()
    req_id = str(getattr(request.state, "request_id", None) or "") or None
    if payload.stream and registry.sarvam.configured:
        try:
            gen = speak_stream_chunks(payload, registry=registry, settings=settings)
            first = await anext(gen, None)
            if first is not None:

                async def _stream():
                    yield first
                    try:
                        async for chunk in gen:
                            yield chunk
                    except Exception:  # noqa: BLE001
                        return

                return StreamingResponse(_stream(), media_type="audio/mpeg")
        except (ProviderError, Exception):  # noqa: BLE001
            pass
    return await speak_voice(payload, registry=registry, settings=settings, request_id=req_id)


@router.post("/understand", response_model=VoiceUnderstandResponse)
async def understand(payload: VoiceUnderstandRequest, request: Request) -> VoiceUnderstandResponse:
    """Extract soil/season/rain/water enums with synonym cross-check and confirmation gating."""
    registry = request.app.state.providers
    settings = getattr(request.app.state, "settings", None) or get_settings()
    return await understand_transcript(payload, registry=registry, settings=settings)
