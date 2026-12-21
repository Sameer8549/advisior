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

from app.config import Settings, get_settings, validate_whatsapp_fail_closed
from app.middleware import SecurityAndLoggingMiddleware, SlidingWindowRateLimiter
from app.observability import configure_observability_logging, init_optional_sentry
from app.providers.base import redact_secrets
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
        # Fail closed immediately if WhatsApp is enabled without credentials/signature secrets.
        validate_whatsapp_fail_closed(cfg)

        app_instance.state.settings = cfg
        # Synchronous fast rules load (~5 ms) so /v1/recommend works immediately on boot.
        app_instance.state.rule_assets = load_rule_assets()
        app_instance.state.model_status = None
        app_instance.state.kb_chunk_count = 0
        app_instance.state.kb_ready = asyncio.Event()
        app_instance.state.warmup_status = {
            "rules": {"status": "ready", "crop_count": len(app_instance.state.rule_assets.crops)},
            "model": {"status": "warming_up"},
            "kb": {"status": "warming_up", "chunks": 0},
            "db": {"status": "warming_up"},
            "provider_validation": {"status": "warming_up"},
        }
        app_instance.state.ask_diagnostics = {
            "kb_chunks": 0,
            "last_request_id": None,
            "stages": {},
        }
        app_instance.state.ttl_cache = {}
        storage = build_storage_adapter(cfg)
        app_instance.state.storage = storage
        registry = ProviderRegistry(cfg, transport=provider_transport)
        app_instance.state.providers = registry

        log = logging.getLogger("advisior.startup")

        async def _background_warmup() -> None:
            # 1) DB readiness check (off event loop)
            try:
                ok, detail = await asyncio.to_thread(check_db_ready, str(cfg.resolved_db_path))
                app_instance.state.warmup_status["db"] = {
                    "status": "ready" if ok else "error",
                    "detail": detail,
                }
            except Exception as exc:  # noqa: BLE001
                log.warning("DB warm-up failed: %s", exc)
                app_instance.state.warmup_status["db"] = {"status": "error", "detail": str(exc)}

            # 2) ML model load (off event loop; /v1/recommend skips ML until ready)
            try:
                ms = await asyncio.to_thread(load_ml_model)
                app_instance.state.model_status = ms
                app_instance.state.warmup_status["model"] = {
                    "status": "ready" if ms.loaded else "degraded",
                    "detail": ms.reason,
                }
            except Exception as exc:  # noqa: BLE001
                log.warning("ML model warm-up failed: %s", exc)
                app_instance.state.warmup_status["model"] = {"status": "error", "detail": str(exc)}

            # 3) KB index load (off event loop; Ask waits briefly then returns 503 warming_up)
            try:
                kb_index = await asyncio.to_thread(load_kb_index)
                chunk_count = len(kb_index.chunks)
                app_instance.state.kb_chunk_count = chunk_count
                app_instance.state.ask_diagnostics["kb_chunks"] = chunk_count
                if chunk_count == 0:
                    log.error("Knowledge base index is empty or missing; run scripts/build_kb.py.")
                    app_instance.state.warmup_status["kb"] = {"status": "empty", "chunks": 0}
                else:
                    app_instance.state.warmup_status["kb"] = {
                        "status": "ready",
                        "chunks": chunk_count,
                    }
            except Exception as exc:  # noqa: BLE001
                log.error("KB index warm-up failed: %s", exc)
                app_instance.state.warmup_status["kb"] = {"status": "error", "detail": str(exc)}
            finally:
                app_instance.state.kb_ready.set()

            # 4) External provider validation with strict timeout — never blocks startup
            try:
                warnings = await asyncio.wait_for(
                    registry.startup_validate(),
                    timeout=cfg.STARTUP_VALIDATE_TIMEOUT_SECONDS,
                )
                app_instance.state.warmup_status["provider_validation"] = {
                    "status": "ready",
                    "warnings_count": len(warnings),
                }
            except TimeoutError:
                log.warning(
                    "Provider startup_validate timed out after %.1fs; marking unverified.",
                    cfg.STARTUP_VALIDATE_TIMEOUT_SECONDS,
                )
                app_instance.state.warmup_status["provider_validation"] = {
                    "status": "unverified",
                    "detail": f"Timed out after {cfg.STARTUP_VALIDATE_TIMEOUT_SECONDS}s",
                }
            except Exception as exc:  # noqa: BLE001
                log.warning("Provider startup_validate failed: %s; marking unverified.", exc)
                app_instance.state.warmup_status["provider_validation"] = {
                    "status": "unverified",
                    "detail": str(exc),
                }

        warmup_task = asyncio.create_task(_background_warmup())
        app_instance.state.warmup_task = warmup_task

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
            if not warmup_task.done():
                warmup_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await warmup_task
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
    app.state.model_status = None
    app.state.kb_chunk_count = 0
    app.state.kb_ready = asyncio.Event()
    app.state.warmup_status = {
        "rules": {"status": "ready", "crop_count": len(app.state.rule_assets.crops)},
        "model": {"status": "warming_up"},
        "kb": {"status": "warming_up", "chunks": 0},
        "db": {"status": "warming_up"},
        "provider_validation": {"status": "warming_up"},
    }
    app.state.ask_diagnostics = {"kb_chunks": 0, "last_request_id": None, "stages": {}}
    app.state.ttl_cache = {}
    app.state.storage = build_storage_adapter(cfg)
    app.state.providers = ProviderRegistry(cfg, transport=provider_transport)
    app.state.sentry_status = sentry_status

    limiter = SlidingWindowRateLimiter(
        max_requests=cfg.RATE_LIMIT_MAX_REQUESTS,
        window_seconds=cfg.RATE_LIMIT_WINDOW_SECONDS,
    )
    expensive_limiter = SlidingWindowRateLimiter(
        max_requests=cfg.RATE_LIMIT_EXPENSIVE_PER_MIN,
        window_seconds=cfg.RATE_LIMIT_WINDOW_SECONDS,
    )
    app.add_middleware(
        SecurityAndLoggingMiddleware,
        max_body_bytes=cfg.MAX_REQUEST_BODY_BYTES,
        trusted_proxy_count=cfg.TRUSTED_PROXY_COUNT,
        limiter=limiter,
        expensive_limiter=expensive_limiter,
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

    @app.exception_handler(Exception)
    async def safe_global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = str(getattr(request.state, "request_id", None) or "")
        err_detail = redact_secrets(str(exc), cfg.secret_values()).replace("\n", " ").strip()[:240]
        logging.getLogger("advisior.errors").error(
            "Unhandled exception request_id=%s path=%s err_type=%s detail=%s",
            req_id or "unknown",
            request.url.path,
            type(exc).__name__,
            err_detail,
        )
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected error occurred. Please try again later.",
                "request_id": req_id or None,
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
    if cfg.WHATSAPP_ENABLED:
        app.include_router(whatsapp.router)
    app.include_router(ndvi.router)
    return app


app = create_app()
