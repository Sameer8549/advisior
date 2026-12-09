"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.providers.registry import ProviderRegistry
from app.services.db import check_db_ready
from app.services.ml_model import load_ml_model
from app.services.rules import load_rule_assets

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

    model_status = getattr(request.app.state, "model_status", None) or load_ml_model()
    model_info = {
        "loaded": model_status.loaded,
        "status": "ok" if model_status.loaded else "degraded",
        "reason": model_status.reason,
        "installed_sklearn": model_status.installed_sklearn,
        "expected_sklearn": model_status.expected_sklearn,
        "covered_crops": model_status.covered_crops or [],
    }

    db_ok, db_detail = check_db_ready(str(settings.resolved_db_path))
    db_info = {"status": "ok" if db_ok else "error", "detail": db_detail}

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
    overall_ok = rules_ok and db_ok
    body = {
        "status": "ready" if overall_ok else "not_ready",
        "checks": {
            "rules": rules_info,
            "model": model_info,
            "db": db_info,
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
