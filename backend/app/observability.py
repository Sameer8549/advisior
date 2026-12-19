"""Observability helpers: secret-redacting JSON logs, Sentry scrubber, and /v1/version."""

from __future__ import annotations

import json
import logging
import subprocess
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import DATA_DIR, REPO_ROOT, Settings

logger = logging.getLogger("advisior.observability")

_SCRUB_KEYS = {
    "authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "x-review-token",
    "x-twilio-signature",
    "x-hub-signature-256",
    "audio",
    "audio_base64",
    "image",
    "photo",
    "file",
    "transcript",
    "phone",
    "phone_number",
    "sender",
    "from",
    "to",
    "email",
    "password",
    "secret",
    "token",
    "api_key",
    "dsn",
    "soil_card",
}


class SecretRedactingFilter(logging.Filter):
    """Scrubs known secret strings from any formatted log record."""

    def __init__(self, secrets: list[str] | None = None) -> None:
        super().__init__()
        self._secrets = [s for s in (secrets or []) if len(s) >= 6]

    def set_secrets(self, secrets: list[str]) -> None:
        self._secrets = [s for s in secrets if len(s) >= 6]

    def filter(self, record: logging.LogRecord) -> bool:
        if not self._secrets:
            return True
        try:
            msg = record.getMessage()
            redacted = msg
            for secret in self._secrets:
                if secret in redacted:
                    redacted = redacted.replace(secret, "[REDACTED]")
            if redacted != msg:
                record.msg = redacted
                record.args = ()
        except Exception:  # noqa: BLE001
            return True
        return True


def configure_observability_logging(settings: Settings) -> None:
    """Attach secret-redaction filter cleanly to the Advisior logger hierarchy."""
    root = logging.getLogger("advisior")
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        root.addHandler(handler)
    root.setLevel(logging.INFO)
    secrets = settings.secret_values()
    existing = [f for f in root.filters if isinstance(f, SecretRedactingFilter)]
    if existing:
        existing[0].set_secrets(secrets)
    else:
        root.addFilter(SecretRedactingFilter(secrets))


def scrub_sentry_value(obj: Any, secrets: list[str]) -> Any:
    """Recursively scrub PII, audio, images, transcripts, and secrets from Sentry payloads."""
    if isinstance(obj, dict):
        cleaned: dict[str, Any] = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in _SCRUB_KEYS or any(
                tok in kl for tok in ("audio", "image", "photo", "transcript", "phone", "secret", "token")
            ):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = scrub_sentry_value(v, secrets)
        return cleaned
    if isinstance(obj, list):
        return [scrub_sentry_value(item, secrets) for item in obj[:50]]
    if isinstance(obj, str):
        out = obj
        for secret in secrets:
            if len(secret) >= 6 and secret in out:
                out = out.replace(secret, "[REDACTED]")
        return out
    return obj


def make_sentry_before_send(secrets: list[str]):
    """Build a strict before_send hook dropping PII, bodies, cookies, audio, and images."""

    def _before_send(event: dict[str, Any], hint: dict[str, Any] | None = None) -> dict[str, Any] | None:
        del hint
        scrubbed = dict(event)
        scrubbed.pop("user", None)
        if "request" in scrubbed and isinstance(scrubbed["request"], dict):
            req = dict(scrubbed["request"])
            req.pop("data", None)
            req.pop("cookies", None)
            req.pop("query_string", None)
            if "headers" in req and isinstance(req["headers"], dict):
                req["headers"] = scrub_sentry_value(req["headers"], secrets)
            scrubbed["request"] = req
        if "extra" in scrubbed:
            scrubbed["extra"] = scrub_sentry_value(scrubbed["extra"], secrets)
        if "contexts" in scrubbed:
            scrubbed["contexts"] = scrub_sentry_value(scrubbed["contexts"], secrets)
        if "breadcrumbs" in scrubbed:
            scrubbed["breadcrumbs"] = scrub_sentry_value(scrubbed["breadcrumbs"], secrets)
        return scrubbed

    return _before_send


def init_optional_sentry(settings: Settings) -> dict[str, Any]:
    """Initialize optional Sentry-compatible reporting strictly when flag + DSN are set."""
    if not settings.SENTRY_ENABLED:
        return {"enabled": False, "reason": "SENTRY_ENABLED=false"}
    dsn = settings.SENTRY_DSN.strip()
    if not dsn:
        return {"enabled": False, "reason": "SENTRY_DSN missing"}
    try:
        import sentry_sdk  # type: ignore[import-not-found]
    except ImportError:
        logger.warning("SENTRY_ENABLED=true but optional package 'sentry-sdk' is not installed.")
        return {"enabled": False, "reason": "sentry-sdk not installed"}

    before_send = make_sentry_before_send(settings.secret_values())
    sentry_sdk.init(
        dsn=dsn,
        environment=settings.SENTRY_ENVIRONMENT,
        send_default_pii=False,
        max_request_body_size="never",
        traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
        before_send=before_send,
        before_breadcrumb=lambda crumb, _hint: scrub_sentry_value(crumb, settings.secret_values()),
    )
    return {"enabled": True, "environment": settings.SENTRY_ENVIRONMENT}


@lru_cache(maxsize=1)
def _resolve_git_sha_from_repo() -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:  # noqa: BLE001
        pass
    return "unknown"


def _read_json_version(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"present": False}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {
                "present": True,
                "version": str(data.get("version") or data.get("rules_version") or "unversioned"),
                "verification": str(data.get("verification") or ""),
            }
        if isinstance(data, list):
            return {"present": True, "count": len(data)}
    except Exception:  # noqa: BLE001
        return {"present": True, "error": "unreadable"}
    return {"present": True}


def build_version_payload(
    settings: Settings,
    *,
    rules_version: str,
    crop_ml_info: dict[str, Any],
    season_risk_info: dict[str, Any],
    flags_version: str,
) -> dict[str, Any]:
    """Assemble secret-free /v1/version payload with git SHA, data, and model versions."""
    git_sha = settings.GIT_SHA.strip() or _resolve_git_sha_from_repo()
    data_files = (
        "crops.json",
        "reasons.json",
        "schemes.json",
        "msp.json",
        "msp_history.json",
        "soil_test_thresholds.json",
        "soil_profiles.json",
        "soil_type_mapping.json",
        "wpi_india.json",
        "kb_index.json",
        "soil/soilgrids_india_v1_meta.json",
    )
    data_versions = {name: _read_json_version(DATA_DIR / name) for name in data_files}
    return {
        "service": "advisior-backend",
        "git_sha": git_sha,
        "build_time": settings.BUILD_TIME.strip() or datetime.now(UTC).isoformat(),
        "rules_version": rules_version,
        "feature_flags_version": flags_version,
        "data_versions": data_versions,
        "models": {
            "crop_ml": crop_ml_info,
            "season_risk": season_risk_info,
        },
        "sentry_enabled": bool(settings.SENTRY_ENABLED and settings.SENTRY_DSN.strip()),
    }
