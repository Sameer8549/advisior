"""Application settings loaded strictly from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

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

    # Groq models
    GROQ_MODEL_REASONING: str = "openai/gpt-oss-120b"
    GROQ_MODEL_FAST: str = "openai/gpt-oss-20b"
    GROQ_MODEL_STT: str = "whisper-large-v3-turbo"
    GROQ_MODEL_GUARD: str = "openai/gpt-oss-safeguard-20b"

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

    def configured_providers(self) -> dict[str, bool]:
        """Return boolean configuration status per provider without exposing keys."""
        return {
            "sarvam": bool(self.SARVAM_API_KEY.strip()),
            "gnani": bool(self.GNANI_API_KEY.strip()),
            "groq": bool(self.GROQ_API_KEY.strip()),
            "data_gov_in": bool(self.DATA_GOV_IN_API_KEY.strip()),
            "open_meteo": True,
        }


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
