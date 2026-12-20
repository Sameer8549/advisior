"""Grounded Ask-the-Advisor SSE and dev-only diagnostics endpoints under /v1."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.config import get_settings
from app.schemas import AskDiagnosticsResponse, AskRequest
from app.services.ask import stream_ask_sse
from app.services.kb import load_kb_index

router = APIRouter(prefix="/v1", tags=["ask"])


@router.post("/ask", response_model=None)
async def ask_advisor(payload: AskRequest, request: Request) -> StreamingResponse | JSONResponse:
    """Answer farmer questions via incremental SSE streaming with grounding, tools, and safety refusals."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    kb_ready = getattr(request.app.state, "kb_ready", None)
    if kb_ready is not None and not kb_ready.is_set():
        try:
            await asyncio.wait_for(kb_ready.wait(), timeout=settings.ASK_KB_WAIT_SECONDS)
        except TimeoutError:
            return JSONResponse(
                status_code=503,
                headers={"Retry-After": "3"},
                content={
                    "status": "warming_up",
                    "detail": "Knowledge base is warming up. Please retry in a few seconds.",
                },
            )
    warmup = getattr(request.app.state, "warmup_status", None) or {}
    kb_state = (warmup.get("kb") or {}).get("status")
    if kb_state == "empty" or kb_state == "error":
        return JSONResponse(
            status_code=503,
            headers={"Retry-After": "10"},
            content={
                "status": "unavailable",
                "detail": "Knowledge base is unavailable.",
            },
        )
    registry = request.app.state.providers
    cache = getattr(request.app.state, "ttl_cache", None)
    request_id = getattr(request.state, "request_id", "") or request.headers.get("x-request-id", "")
    diagnostics_sink = getattr(request.app.state, "ask_diagnostics", None)
    return StreamingResponse(
        stream_ask_sse(
            payload,
            registry=registry,
            settings=settings,
            cache=cache,
            request_id=request_id,
            diagnostics_sink=diagnostics_sink,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/ask/diagnostics", response_model=AskDiagnosticsResponse)
async def ask_diagnostics(request: Request) -> AskDiagnosticsResponse:
    """Dev-only non-PII pipeline diagnostics endpoint (active only when DEBUG_TOOLS=1)."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    if not settings.DEBUG_TOOLS:
        raise HTTPException(status_code=404, detail="Not found")

    registry = request.app.state.providers
    kb_idx = load_kb_index()
    diag = getattr(request.app.state, "ask_diagnostics", None) or {}
    return AskDiagnosticsResponse(
        debug_enabled=True,
        kb_chunks=len(kb_idx.chunks),
        last_request_id=diag.get("last_request_id"),
        groq_configured=registry.groq.configured,
        sarvam_configured=registry.sarvam.configured,
        trends_tool_enabled=settings.ENABLE_TRENDS_TOOL,
        stages=dict(diag.get("stages") or {}),
        stage_timings_ms=dict(diag.get("stage_timings_ms") or {}),
    )
