"""Application settings loaded strictly from environment variables."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("advisior.config")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
ENV_FILE = BACKEND_DIR / ".env"
DATA_DIR = Path(__file__).resolve().parent / "data"


class Settings(BaseSettings):
    """Typed configuration for Advisior backend."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Security & network
    FRONTEND_ORIGIN: str = "http://localhost:4173"
    DB_PATH: str = str(DATA_DIR / "advisior.db")
    TRUSTED_PROXY_COUNT: int = Field(default=1, ge=0, le=10)
    RATE_LIMIT_MAX_REQUESTS: int = Field(default=60, ge=1)
    RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1)
    MAX_REQUEST_BODY_BYTES: int = Field(default=65536, ge=1024)

    # Deterministic rule weights (must sum to 1.0)
    RULE_WEIGHT_SOIL: float = 0.35
    RULE_WEIGHT_SEASON: float = 0.30
    RULE_WEIGHT_RAIN: float = 0.20
    RULE_WEIGHT_WATER: float = 0.15
    ML_ADJUSTMENT_MAX: float = 10.0
    RULES_VERSION: str = "2026.12.0-todo-verify"

    # External provider keys (secrets: never log or expose values)
    SARVAM_API_KEY: str = ""
    GNANI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    DATA_GOV_IN_API_KEY: str = ""
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""

    # Provider endpoints & defaults
    SARVAM_BASE_URL: str = "https://api.sarvam.ai"
    SARVAM_STT_MODEL: str = "saaras:v4"
    SARVAM_TTS_MODEL: str = "bulbul:v3"
    SARVAM_TTS_SPEAKER: str = "shubh"
    SARVAM_TRANSLATE_MODEL: str = "sarvam-translate:v1"

    GNANI_BASE_URL: str = "https://api.vachana.ai"
    GNANI_STT_MODEL: str = "prisma-v3.0"
    GNANI_TTS_MODEL: str = "timbre-v3.0"
    GNANI_TTS_VOICE: str = "Shivani"

    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL_REASONING: str = "openai/gpt-oss-120b"
    GROQ_MODEL_FAST: str = "openai/gpt-oss-20b"
    GROQ_MODEL_STT: str = "whisper-large-v3-turbo"
    GROQ_MODEL_GUARD: str = "openai/gpt-oss-safeguard-20b"

    OPENMETEO_BASE_URL: str = "https://api.open-meteo.com/v1"
    AGMARKNET_BASE_URL: str = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

    # Provider runtime & live-test budgets
    PROVIDER_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0, le=120.0)
    PROVIDER_PROBE_TTL_SECONDS: float = Field(default=60.0, ge=1.0, le=600.0)
    LIVE_TEST_BUDGET_SARVAM: int = Field(default=20, ge=0)
    LIVE_TEST_BUDGET_GNANI: int = Field(default=5, ge=0)
    LIVE_TEST_BUDGET_GROQ: int = Field(default=15, ge=0)
    LIVE_TEST_BUDGET_DATA_GOV_IN: int = Field(default=5, ge=0)
    LIVE_TEST_BUDGET_OPEN_METEO: int = Field(default=5, ge=0)

    @property
    def resolved_db_path(self) -> Path:
        p = Path(self.DB_PATH)
        if p.is_absolute():
            return p
        return (REPO_ROOT / p).resolve()

    @property
    def cors_origins(self) -> list[str]:
        origins = [item.strip() for item in self.FRONTEND_ORIGIN.split(",") if item.strip()]
        return origins or ["http://localhost:4173"]

    def secret_values(self) -> list[str]:
        """Return non-empty secret strings for redaction only; never log or return externally."""
        raw = [
            self.SARVAM_API_KEY,
            self.GNANI_API_KEY,
            self.GROQ_API_KEY,
            self.DATA_GOV_IN_API_KEY,
            self.VAPID_PRIVATE_KEY,
        ]
        return [val.strip() for val in raw if val and val.strip()]

    def configured_providers(self) -> dict[str, bool]:
        """Return boolean configuration status per provider without exposing keys."""
        return {
            "sarvam": bool(self.SARVAM_API_KEY.strip()),
            "gnani": bool(self.GNANI_API_KEY.strip()),
            "groq": bool(self.GROQ_API_KEY.strip()),
            "data_gov_in": bool(self.DATA_GOV_IN_API_KEY.strip()),
            "open_meteo": True,
        }


def validate_startup_config(settings: Settings) -> list[str]:
    """Validate optional keys at startup; warn loudly and disable feature without crashing."""
    warnings: list[str] = []
    optional_features = [
        ("SARVAM_API_KEY", settings.SARVAM_API_KEY, "Sarvam STT/TTS/Translate/Soil-Card Vision disabled"),
        ("GNANI_API_KEY", settings.GNANI_API_KEY, "Gnani STT/TTS fallback disabled"),
        ("GROQ_API_KEY", settings.GROQ_API_KEY, "Groq LLM, guard, and Whisper fallback disabled"),
        ("DATA_GOV_IN_API_KEY", settings.DATA_GOV_IN_API_KEY, "Agmarknet mandi prices disabled"),
        ("VAPID_PUBLIC_KEY", settings.VAPID_PUBLIC_KEY, "Web Push reminders disabled"),
    ]
    for name, value, disabled_msg in optional_features:
        if not value.strip():
            msg = f"Optional key {name} is missing: {disabled_msg}."
            logger.warning(msg)
            warnings.append(msg)
    return warnings


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
