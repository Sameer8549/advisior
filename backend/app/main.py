"""FastAPI application entrypoint for Advisior (Crop Advisor)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.middleware import SecurityAndLoggingMiddleware, SlidingWindowRateLimiter
from app.observability import configure_observability_logging, init_optional_sentry
from app.providers.registry import ProviderRegistry
from app.routers import (
    ask,
    community,
    crops,
    flags,
    health,
    insights,
    languages,
    mandi,
    ndvi,
    planner,
    push,
    review,
    soil,
    soil_card,
    voice,
    weather,
    whatsapp,
)
from app.services.db import check_db_ready
from app.services.kb import load_kb_index
from app.services.ml_model import load_ml_model
from app.services.push import dispatch_due_push_reminders, get_push_disabled_reason
from app.services.rules import load_rule_assets
from app.services.storage import build_storage_adapter


def _configure_logging() -> None:
    root = logging.getLogger("advisior")
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        root.addHandler(handler)
    root.setLevel(logging.INFO)


def create_app(
    settings: Settings | None = None,
    *,
    provider_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Application factory enabling clean configuration and transport overrides in tests."""
    _configure_logging()
    cfg = settings or get_settings()
    configure_observability_logging(cfg)
    sentry_status = init_optional_sentry(cfg)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        app_instance.state.settings = cfg
        app_instance.state.rule_assets = load_rule_assets()
        app_instance.state.model_status = load_ml_model()
        kb_index = load_kb_index()
        if not kb_index.chunks:
            raise RuntimeError(
                "Knowledge base index is empty or missing; run scripts/build_kb.py before starting."
            )
        app_instance.state.kb_chunk_count = len(kb_index.chunks)
        app_instance.state.ask_diagnostics = {
            "kb_chunks": len(kb_index.chunks),
            "last_request_id": None,
            "stages": {},
        }
        app_instance.state.ttl_cache = {}
        check_db_ready(str(cfg.resolved_db_path))
        storage = build_storage_adapter(cfg)
        app_instance.state.storage = storage
        registry = ProviderRegistry(cfg, transport=provider_transport)
        await registry.startup_validate()
        app_instance.state.providers = registry

        push_task: asyncio.Task[None] | None = None
        if cfg.push_effectively_enabled:

            async def _push_loop() -> None:
                while True:
                    await asyncio.sleep(cfg.PUSH_SCHEDULER_INTERVAL_SECONDS)
                    try:
                        await dispatch_due_push_reminders(
                            storage,
                            registry=registry,
                            settings=cfg,
                            cache=app_instance.state.ttl_cache,
                        )
                    except Exception as exc:  # noqa: BLE001
                        logging.getLogger("advisior.push").warning("Scheduler cycle failed: %s", exc)

            push_task = asyncio.create_task(_push_loop())
        else:
            logging.getLogger("advisior.push").info(
                "Web Push scheduler inactive: %s", get_push_disabled_reason(cfg)
            )

        try:
            yield
        finally:
            if push_task is not None:
                push_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await push_task
            await registry.aclose()

    app = FastAPI(
        title="Advisior (Crop Advisor) API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.rule_assets = load_rule_assets()
    app.state.model_status = load_ml_model()
    app.state.kb_chunk_count = 0
    app.state.ask_diagnostics = {"kb_chunks": 0, "last_request_id": None, "stages": {}}
    app.state.ttl_cache = {}
    app.state.storage = build_storage_adapter(cfg)
    app.state.providers = ProviderRegistry(cfg, transport=provider_transport)
    app.state.sentry_status = sentry_status

    limiter = SlidingWindowRateLimiter(
        max_requests=cfg.RATE_LIMIT_MAX_REQUESTS,
        window_seconds=cfg.RATE_LIMIT_WINDOW_SECONDS,
    )
    app.add_middleware(
        SecurityAndLoggingMiddleware,
        max_body_bytes=cfg.MAX_REQUEST_BODY_BYTES,
        trusted_proxy_count=cfg.TRUSTED_PROXY_COUNT,
        limiter=limiter,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID", "Cache-Control", "Pragma"],
    )

    @app.exception_handler(RequestValidationError)
    async def readable_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
            errors.append(
                {
                    "field": loc or "request",
                    "message": err.get("msg", "Invalid value"),
                }
            )
        summary = "; ".join(f"{item['field']}: {item['message']}" for item in errors)
        return JSONResponse(
            status_code=422,
            content={
                "detail": f"Invalid input: {summary}",
                "errors": errors,
            },
        )

    app.include_router(health.router)
    app.include_router(crops.router)
    app.include_router(languages.router)
    app.include_router(voice.router)
    app.include_router(weather.router)
    app.include_router(insights.router)
    app.include_router(mandi.router)
    app.include_router(ask.router)
    app.include_router(soil_card.router)
    app.include_router(planner.router)
    app.include_router(push.router)
    app.include_router(soil.router)
    app.include_router(community.router)
    app.include_router(flags.router)
    app.include_router(review.router)
    app.include_router(whatsapp.router)
    app.include_router(ndvi.router)
    return app


app = create_app()
