"""Health and readiness endpoints."""

from __future__ import annotations

import asyncio
import hmac

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.observability import build_version_payload
from app.providers.registry import ProviderRegistry
from app.services.db import check_db_ready
from app.services.feature_flags import load_feature_flags_config
from app.services.ml_model import load_ml_model
from app.services.rules import load_rule_assets
from app.services.season_risk import get_season_risk_service

router = APIRouter(tags=["health"])


def _build_health() -> dict:
    return {"status": "ok"}


async def _build_ready(request: Request) -> tuple[int, dict]:
    settings = getattr(request.app.state, "settings", None) or get_settings()

    try:
        assets = getattr(request.app.state, "rule_assets", None) or load_rule_assets()
        rules_ok = len(assets.crops) > 0
        rules_info = {
            "status": "ok" if rules_ok else "unavailable",
            "version": assets.rules_version,
            "crop_count": len(assets.crops),
            "source": assets.source_file,
        }
    except Exception as exc:  # noqa: BLE001
        rules_ok = False
        rules_info = {"status": "error", "detail": str(exc)}

    model_status = getattr(request.app.state, "model_status", None)
    if model_status is None:
        warmup_model = (getattr(request.app.state, "warmup_status", None) or {}).get("model") or {}
        model_info = {
            "loaded": False,
            "status": str(warmup_model.get("status") or "warming_up"),
            "reason": str(warmup_model.get("detail") or "Model is warming up in the background."),
            "installed_sklearn": None,
            "expected_sklearn": None,
            "covered_crops": [],
        }
    else:
        model_info = {
            "loaded": model_status.loaded,
            "status": "ok" if model_status.loaded else "degraded",
            "reason": model_status.reason,
            "installed_sklearn": model_status.installed_sklearn,
            "expected_sklearn": model_status.expected_sklearn,
            "covered_crops": model_status.covered_crops or [],
        }

    warmup_state = getattr(request.app.state, "warmup_status", None) or {}
    db_warm = warmup_state.get("db") or {}
    if db_warm.get("status") == "warming_up":
        db_ok = True
        db_info = {"status": "warming_up", "detail": "Initializing database in background."}
    else:
        db_ok, db_detail = check_db_ready(str(settings.resolved_db_path))
        db_info = {"status": "ok" if db_ok else "error", "detail": db_detail}

    storage = getattr(request.app.state, "storage", None)
    persistence_ok = True
    if storage is not None and hasattr(storage, "persistence_status"):
        pstatus = dict(storage.persistence_status())
        if hasattr(storage, "check_ready"):
            p_ok, p_detail = await asyncio.to_thread(storage.check_ready)
            persistence_ok = bool(p_ok)
            pstatus["status"] = "ok" if p_ok else "error"
            pstatus["probe_detail"] = p_detail
        else:
            pstatus["status"] = "ok" if db_ok else "error"
        persistence_info = pstatus
    else:
        persistence_info = {
            "backend": settings.STORAGE_BACKEND,
            "persistent_verified": bool(settings.PERSISTENT_STORE_VERIFIED),
            "status": "ok" if db_ok else "error",
        }

    registry: ProviderRegistry | None = getattr(request.app.state, "providers", None)
    provider_probes: dict[str, dict] = {}
    groq_models_info: dict = {
        "models_checked": False,
        "missing_models": [],
        "available_count": 0,
    }
    startup_warnings: list[str] = []

    if registry is not None:
        probes = await registry.probe_all()
        provider_probes = {name: probe.model_dump(mode="json") for name, probe in probes.items()}
        groq_models_info = {
            "models_checked": registry.groq.models_checked,
            "missing_models": registry.groq.missing_models,
            "available_count": len(registry.groq.available_models),
        }
        startup_warnings = list(registry.startup_warnings)

    providers = settings.configured_providers()
    kb_chunks = int(getattr(request.app.state, "kb_chunk_count", 0) or 0)
    kb_warm = warmup_state.get("kb") or {
        "status": "ready" if kb_chunks > 0 else "warming_up",
        "chunks": kb_chunks,
    }
    warmup_report = {
        "rules": warmup_state.get("rules") or {"status": "ready" if rules_ok else "error"},
        "model": warmup_state.get("model")
        or {"status": "ready" if (model_status and model_status.loaded) else "warming_up"},
        "kb": kb_warm,
        "db": warmup_state.get("db") or {"status": "ready" if db_ok else "error"},
        "provider_validation": warmup_state.get("provider_validation") or {"status": "warming_up"},
    }
    # In production, an empty or failed KB after warm-up MUST fail /ready so deploys never pass silently.
    kb_blocks_ready = settings.APP_ENV == "production" and kb_warm.get("status") in {"empty", "error"}
    overall_ok = rules_ok and db_ok and persistence_ok and not kb_blocks_ready
    git_sha = settings.GIT_SHA.strip() or "unknown"
    build_time = settings.BUILD_TIME.strip() or "unknown"
    body = {
        "status": "ready" if overall_ok else "not_ready",
        "version": {"git_sha": git_sha, "build_time": build_time},
        "checks": {
            "rules": rules_info,
            "model": model_info,
            "db": db_info,
            "persistence": persistence_info,
            "warmup": warmup_report,
            "providers": providers,
            "provider_probes": provider_probes,
            "groq_models": groq_models_info,
            "startup_warnings": startup_warnings,
        },
    }
    return (200 if overall_ok else 503), body


@router.get("/health")
@router.get("/v1/health")
async def health() -> dict:
    return _build_health()


@router.get("/ready")
@router.get("/v1/ready")
async def ready(request: Request) -> JSONResponse:
    code, body = await _build_ready(request)
    return JSONResponse(status_code=code, content=body)


@router.get("/v1/version")
async def version(request: Request) -> dict:
    """Return service git SHA, rules/data versions, and loaded ML model metadata."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    try:
        assets = getattr(request.app.state, "rule_assets", None) or load_rule_assets()
        rules_version = assets.rules_version
    except Exception:  # noqa: BLE001
        rules_version = settings.RULES_VERSION

    ms = getattr(request.app.state, "model_status", None) or load_ml_model()
    crop_ml = {
        "loaded": bool(ms.loaded),
        "reason": ms.reason,
        "installed_sklearn": ms.installed_sklearn,
        "expected_sklearn": ms.expected_sklearn,
    }
    try:
        sr = get_season_risk_service()
        sr_meta = getattr(sr, "meta", None) or {}
        season_risk = {
            "loaded": bool(getattr(sr, "loaded", False)),
            "reason": str(getattr(sr, "reason", "") or ""),
            "model_version": str(sr_meta.get("model_version") or sr_meta.get("selected_model") or "") or None,
        }
    except Exception:  # noqa: BLE001
        season_risk = {"loaded": False, "reason": "unavailable"}

    try:
        flags_version = load_feature_flags_config().version
    except Exception:  # noqa: BLE001
        flags_version = "unavailable"

    return build_version_payload(
        settings,
        rules_version=rules_version,
        crop_ml_info=crop_ml,
        season_risk_info=season_risk,
        flags_version=flags_version,
    )


_FORWARDING_HEADER_NAMES = (
    "x-forwarded-for",
    "x-real-ip",
    "forwarded",
    "cf-connecting-ip",
    "true-client-ip",
    "x-client-ip",
    "x-forwarded-proto",
    "x-forwarded-host",
    "x-forwarded-port",
)


@router.get("/v1/debug/proxy-hops")
async def debug_proxy_hops(request: Request) -> dict[str, object]:
    """Return ONLY X-Forwarded-For hop count & forwarding header names (never IP addresses).

    Strictly gated behind DEBUG_TOOLS=true AND a constant-time X-Proxy-Debug-Token match.
    """
    settings = getattr(request.app.state, "settings", None) or get_settings()
    expected = settings.PROXY_DEBUG_TOKEN.strip()
    if not settings.DEBUG_TOOLS or not expected:
        raise HTTPException(status_code=404, detail="Not found.")
    provided = (request.headers.get("x-proxy-debug-token") or "").strip()
    if not provided or not hmac.compare_digest(expected, provided):
        raise HTTPException(status_code=403, detail="Invalid debug token.")
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    xff_count = len([part for part in xff.split(",") if part.strip()]) if xff else 0
    present = sorted(name for name in _FORWARDING_HEADER_NAMES if name in request.headers)
    return {"xff_count": xff_count, "forwarding_headers": present}
