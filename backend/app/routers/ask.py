"""Grounded Ask-the-Advisor SSE endpoint under /v1."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.config import get_settings
from app.schemas import AskRequest
from app.services.ask import stream_ask_sse

router = APIRouter(prefix="/v1", tags=["ask"])


@router.post("/ask")
async def ask_advisor(payload: AskRequest, request: Request) -> StreamingResponse:
    """Answer farmer questions via SSE streaming with grounding, tool calls, and safety refusals."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    return StreamingResponse(
        stream_ask_sse(payload, registry=registry, settings=settings, cache=cache),
        media_type="text/event-stream",
    )
