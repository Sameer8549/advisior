"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.services.db import check_db_ready
from app.services.ml_model import load_ml_model
from app.services.rules import load_rule_assets

router = APIRouter(tags=["health"])


def _build_health() -> dict:
    return {"status": "ok"}


def _build_ready(request: Request) -> tuple[int, dict]:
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

    providers = settings.configured_providers()
    overall_ok = rules_ok and db_ok
    body = {
        "status": "ready" if overall_ok else "not_ready",
        "checks": {
            "rules": rules_info,
            "model": model_info,
            "db": db_info,
            "providers": providers,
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
    code, body = _build_ready(request)
    return JSONResponse(status_code=code, content=body)
