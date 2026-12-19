"""Validated feature-flags loader & runtime evaluation (all new flags default off)."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError, model_validator

from app.config import DATA_DIR, Settings

logger = logging.getLogger("advisior.flags")

FLAGS_FILE = DATA_DIR / "feature_flags.json"


class FeatureFlagDef(BaseModel):
    """Schema for a single feature flag entry in feature_flags.json."""

    key: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    enabled: bool = False
    default: bool = False
    description: str = Field(..., min_length=3, max_length=240)
    owner: str = Field(..., min_length=2, max_length=64)
    tests_gate: str = Field(..., min_length=3, max_length=160)
    updated_at: str = Field(..., min_length=8, max_length=32)


class FeatureFlagsConfig(BaseModel):
    """Validated root schema for backend/app/data/feature_flags.json."""

    version: str = Field(..., min_length=1, max_length=32)
    updated_at: str = Field(..., min_length=8, max_length=32)
    flags: list[FeatureFlagDef] = Field(..., min_length=1)

    @model_validator(mode="after")
    def _unique_keys(self) -> FeatureFlagsConfig:
        seen: set[str] = set()
        for item in self.flags:
            if item.key in seen:
                raise ValueError(f"Duplicate feature flag key: {item.key!r}")
            seen.add(item.key)
        return self


@lru_cache(maxsize=1)
def load_feature_flags_config(path: str | None = None) -> FeatureFlagsConfig:
    """Load and strictly validate feature_flags.json (fails loudly on invalid schema)."""
    target = Path(path) if path else FLAGS_FILE
    if not target.is_file():
        raise FileNotFoundError(f"Feature flags config missing: {target}")
    raw = json.loads(target.read_text(encoding="utf-8"))
    return FeatureFlagsConfig.model_validate(raw)


def resolve_feature_flags(
    settings: Settings,
    config: FeatureFlagsConfig | None = None,
) -> dict[str, Any]:
    """Resolve effective boolean flags combining validated defaults, env flags, and overrides."""
    cfg = config or load_feature_flags_config()
    effective: dict[str, bool] = {item.key: bool(item.enabled) for item in cfg.flags}

    # Bind hard runtime guards for security-sensitive integrations
    effective["whatsapp_webhook"] = bool(settings.WHATSAPP_ENABLED)
    effective["whatsapp_voice_replies"] = bool(
        settings.WHATSAPP_ENABLED and settings.WHATSAPP_SEND_VOICE_REPLIES
    )
    effective["expert_review_console"] = bool(
        settings.EXPERT_REVIEW_ENABLED and settings.EXPERT_REVIEW_TOKEN.strip()
    )
    effective["sentry_error_reporting"] = bool(
        settings.SENTRY_ENABLED and settings.SENTRY_DSN.strip()
    )
    effective["satellite_ndvi_plot"] = bool(settings.SATELLITE_NDVI_ENABLED)

    override_raw = settings.FEATURE_FLAGS_OVERRIDES_JSON.strip()
    if override_raw:
        try:
            parsed = json.loads(override_raw)
        except ValueError as exc:
            raise ValidationError.from_exception_data(
                "FEATURE_FLAGS_OVERRIDES_JSON",
                [
                    {
                        "type": "value_error",
                        "loc": ("overrides",),
                        "input": override_raw,
                        "ctx": {"error": exc},
                    }
                ],
            ) from exc
        if not isinstance(parsed, dict):
            raise ValueError("FEATURE_FLAGS_OVERRIDES_JSON must be a JSON object of {flag: bool}.")
        for k, v in parsed.items():
            if k not in effective:
                logger.warning("Ignoring unknown feature flag override key=%r", k)
                continue
            if not isinstance(v, bool):
                raise ValueError(f"Feature flag override for {k!r} must be boolean.")
            # Security-gated flags cannot bypass missing credentials via override JSON
            if k in {
                "whatsapp_webhook",
                "expert_review_console",
                "sentry_error_reporting",
                "satellite_ndvi_plot",
            }:
                continue
            effective[k] = v

    return {
        "version": cfg.version,
        "updated_at": cfg.updated_at,
        "flags": effective,
        "items": [
            {
                "key": item.key,
                "enabled": effective[item.key],
                "default": item.default,
                "description": item.description,
                "tests_gate": item.tests_gate,
            }
            for item in cfg.flags
        ],
    }
