"""Application settings loaded strictly from environment variables."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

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
    APP_ENV: Literal["development", "staging", "production"] = "development"
    FRONTEND_ORIGIN: str = (
        "http://localhost:4173,http://127.0.0.1:4173,http://localhost:8443,http://127.0.0.1:8443"
    )
    DB_PATH: str = str(DATA_DIR / "advisior.db")
    STORAGE_BACKEND: Literal["sqlite", "catalyst_datastore"] = "sqlite"
    PERSISTENT_STORE_VERIFIED: bool = False
    DATASTORE_DC: Literal["in", "us", "eu", "au"] = "in"
    DATASTORE_PROJECT_ID: str = ""
    DATASTORE_ENVIRONMENT: Literal["Development", "Production"] = "Development"
    DATASTORE_CLIENT_ID: str = ""
    DATASTORE_CLIENT_SECRET: str = ""
    DATASTORE_REFRESH_TOKEN: str = ""
    DATASTORE_TIMEOUT_SECONDS: float = Field(default=10.0, ge=2.0, le=25.0)
    STARTUP_VALIDATE_TIMEOUT_SECONDS: float = Field(default=3.0, ge=0.5, le=10.0)
    ASK_KB_WAIT_SECONDS: float = Field(default=3.0, ge=0.1, le=10.0)
    TRUSTED_PROXY_COUNT: int = Field(default=1, ge=0, le=10)
    RATE_LIMIT_MAX_REQUESTS: int = Field(default=60, ge=1)
    RATE_LIMIT_EXPENSIVE_PER_MIN: int = Field(default=10, ge=1)
    RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1)
    MAX_REQUEST_BODY_BYTES: int = Field(default=65536, ge=1024)
    TTS_CACHE_DIR: str = ""
    DEBUG_TOOLS: bool = False
    PROXY_DEBUG_TOKEN: str = ""
    ENABLE_TRENDS_TOOL: bool = True
    ASK_OVERALL_TIMEOUT_SECONDS: float = Field(default=20.0, ge=5.0, le=60.0)

    # Deterministic rule weights without soil test (must sum to 1.0)
    RULE_WEIGHT_SOIL: float = 0.35
    RULE_WEIGHT_SEASON: float = 0.30
    RULE_WEIGHT_RAIN: float = 0.20
    RULE_WEIGHT_WATER: float = 0.15

    # Deterministic rule weights with soil test (>=2 sub-factors, must sum to 1.0)
    RULE_WEIGHT_SOIL_TEST: float = 0.30
    RULE_WEIGHT_SOIL_WITH_TEST: float = 0.20
    RULE_WEIGHT_SEASON_WITH_TEST: float = 0.25
    RULE_WEIGHT_RAIN_WITH_TEST: float = 0.15
    RULE_WEIGHT_WATER_WITH_TEST: float = 0.10
    ML_ADJUSTMENT_MAX: float = 10.0
    SEASON_RISK_ENABLE_RANKING: bool = True
    SEASON_RISK_MAX_ADJUSTMENT: float = Field(default=10.0, ge=0.0, le=10.0)
    RULES_VERSION: str = "2026.12.0-todo-verify"

    # External provider keys (secrets: never log or expose values)
    SARVAM_API_KEY: str = ""
    GNANI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    DATA_GOV_IN_API_KEY: str = ""
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_SUBJECT: str = "mailto:admin@example.com"
    PUSH_SCHEDULER_INTERVAL_SECONDS: int = Field(default=3600, ge=60)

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
    OPENMETEO_ARCHIVE_BASE_URL: str = "https://archive-api.open-meteo.com/v1"
    AGMARKNET_BASE_URL: str = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

    # Weather, outlook & mandi cache TTLs
    WEATHER_CACHE_TTL_SECONDS: int = Field(default=900, ge=60)
    OUTLOOK_CACHE_TTL_SECONDS: int = Field(default=86400, ge=60)
    MANDI_CACHE_TTL_SECONDS: int = Field(default=900, ge=60)
    OUTLOOK_ARCHIVE_YEARS: int = Field(default=7, ge=1, le=20)
    OUTLOOK_RAIN_LOW_MAX_MM: float = 400.0
    OUTLOOK_RAIN_HIGH_MIN_MM: float = 800.0
    INSIGHTS_ARCHIVE_YEARS: int = Field(default=30, ge=5, le=40)
    INSIGHTS_ARCHIVE_CACHE_TTL_SECONDS: int = Field(default=604800, ge=3600)
    INSIGHTS_DRY_SPELL_THRESHOLD_MM: float = 2.5
    INSIGHTS_WARM_LATENCY_BUDGET_MS: float = 1500.0

    # Deterministic day-advisor thresholds (TODO-VERIFY against ICAR/IMD agro-met advisories)
    DAY_HEAVY_RAIN_24H_MM: float = 35.0
    DAY_SOW_RAIN_MAX_24H_MM: float = 25.0
    DAY_SPRAY_RAIN_WAIT_MM: float = 2.0
    DAY_HARVEST_RAIN_AVOID_MM: float = 10.0
    DAY_HARVEST_RAIN_WAIT_MM: float = 2.0
    DAY_SPRAY_WIND_WAIT_KMH: float = 15.0
    DAY_STRONG_WIND_ALERT_KMH: float = 30.0
    DAY_HEAT_ALERT_C: float = 38.0
    DAY_FROST_ALERT_C: float = 4.0
    DAY_FIELD_WORK_RAIN_MAX_MM: float = 5.0
    DAY_DRY_SOIL_MOISTURE: float = 0.12
    DAY_WET_SOIL_MOISTURE: float = 0.40
    DAY_IRRIGATION_ET0_MM: float = 4.5
    DAY_THRESHOLDS_SOURCE: str = (
        "TODO-VERIFY: Conservative IMD / ICAR agro-met operational weather thresholds "
        "(pending agronomist sign-off)"
    )

    # WhatsApp webhook & bot integration (disabled by default; no public webhook registered)
    WHATSAPP_ENABLED: bool = False
    WHATSAPP_PROVIDER: Literal["meta", "twilio"] = "meta"
    WHATSAPP_META_GRAPH_VERSION: str = "v21.0"
    WHATSAPP_META_APP_SECRET: str = ""
    WHATSAPP_META_ACCESS_TOKEN: str = ""
    WHATSAPP_META_PHONE_NUMBER_ID: str = ""
    WHATSAPP_META_VERIFY_TOKEN: str = ""
    WHATSAPP_PUBLIC_NUMBER: str = ""
    WHATSAPP_SANDBOX: bool = False
    WHATSAPP_ALLOW_SANDBOX_IN_PROD: bool = False
    WHATSAPP_SANDBOX_JOIN_PHRASE: str = ""
    WHATSAPP_MONTHLY_MESSAGE_CAP: int = Field(default=800, ge=1, le=100_000)
    WHATSAPP_WINDOW_HOURS: int = Field(default=24, ge=1, le=24)
    WHATSAPP_ASYNC_TIMEOUT_SECONDS: float = Field(default=25.0, ge=1.0, le=30.0)
    WHATSAPP_TWILIO_ACCOUNT_SID: str = ""
    WHATSAPP_TWILIO_AUTH_TOKEN: str = ""
    WHATSAPP_TWILIO_FROM: str = ""
    WHATSAPP_TWILIO_WEBHOOK_URL: str = ""
    WHATSAPP_PUBLIC_BASE_URL: str = ""
    WHATSAPP_MEDIA_SIGNING_SECRET: str = ""
    WHATSAPP_MEDIA_SIGNING_SECRET_PREVIOUS: str = ""
    WHATSAPP_TWILIO_CONTENT_RETENTION: Literal["retain", "discard"] = "discard"
    WHATSAPP_TWILIO_ADDRESS_RETENTION: Literal["retain", "obfuscate"] = "obfuscate"
    WHATSAPP_TWILIO_LIST_LANG_SID: str = ""
    WHATSAPP_TWILIO_QUICK_REPLY_SID: str = ""
    WHATSAPP_HASH_SALT: str = ""
    WHATSAPP_PHONE_HASH_SALT: str = ""
    WHATSAPP_SESSION_TTL_MINUTES: int = Field(default=60, ge=5, le=1440)
    WHATSAPP_SEEN_TTL_HOURS: int = Field(default=48, ge=1, le=168)
    WHATSAPP_RATE_LIMIT_PER_MIN: int = Field(default=12, ge=1, le=120)
    WHATSAPP_MEDIA_RATE_LIMIT_PER_MIN: int = Field(default=4, ge=1, le=30)
    WHATSAPP_MAX_TEXT_CHARS: int = Field(default=1000, ge=100, le=4096)
    WHATSAPP_MAX_MEDIA_BYTES: int = Field(default=2_097_152, ge=65536, le=5_242_880)
    WHATSAPP_SEND_VOICE_REPLIES: bool = False
    WHATSAPP_SEND_IMAGES: bool = True
    WHATSAPP_PUBLIC_MEDIA_BASE_URL: str = ""
    WHATSAPP_PUBLIC_APP_URL: str = ""

    # Observability & optional Sentry-compatible reporting (strictly off by default)
    GIT_SHA: str = ""
    BUILD_TIME: str = ""
    SENTRY_ENABLED: bool = False
    SENTRY_DSN: str = ""
    SENTRY_ENVIRONMENT: str = "development"
    SENTRY_TRACES_SAMPLE_RATE: float = Field(default=0.0, ge=0.0, le=1.0)

    # Feature flags override JSON (strictly validated; empty uses feature_flags.json defaults)
    FEATURE_FLAGS_OVERRIDES_JSON: str = ""

    # Internal Expert Review Console (disabled by default; fails closed without token)
    EXPERT_REVIEW_ENABLED: bool = False
    EXPERT_REVIEW_TOKEN: str = ""

    # Satellite NDVI plot timeline (CDSE Sentinel Hub Statistical API, off by default)
    SATELLITE_NDVI_ENABLED: bool = False
    SATELLITE_NDVI_PROVIDER: Literal["cdse"] = "cdse"
    CDSE_CLIENT_ID: str = ""
    CDSE_CLIENT_SECRET: str = ""
    CDSE_AUTH_URL: str = (
        "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
    )
    CDSE_STATS_URL: str = "https://sh.dataspace.copernicus.eu/api/v1/statistics"
    SATELLITE_NDVI_MAX_AREA_HA: float = Field(default=25.0, ge=0.1, le=100.0)
    SATELLITE_NDVI_CACHE_TTL_SECONDS: int = Field(default=86400, ge=300)
    SATELLITE_NDVI_MIN_VALID_RATIO: float = Field(default=0.5, ge=0.1, le=1.0)

    # Provider runtime & live-test budgets (in-memory UTC-day counters; reset on cold start)
    DAILY_BUDGET_SARVAM: int = Field(default=200, ge=0)
    DAILY_BUDGET_GNANI: int = Field(default=200, ge=0)
    DAILY_BUDGET_GROQ: int = Field(default=300, ge=0)
    DAILY_BUDGET_DATA_GOV_IN: int = Field(default=500, ge=0)
    PROVIDER_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0, le=120.0)
    PROVIDER_PROBE_TTL_SECONDS: float = Field(default=60.0, ge=1.0, le=600.0)
    LIVE_TEST_BUDGET_SARVAM: int = Field(default=20, ge=0)
    LIVE_TEST_BUDGET_GNANI: int = Field(default=5, ge=0)
    LIVE_TEST_BUDGET_GROQ: int = Field(default=15, ge=0)
    LIVE_TEST_BUDGET_DATA_GOV_IN: int = Field(default=15, ge=0)
    LIVE_TEST_BUDGET_OPEN_METEO: int = Field(default=25, ge=0)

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

    @property
    def push_effectively_enabled(self) -> bool:
        """Enable Web Push only when VAPID keys AND a verified persistent store exist."""
        return bool(
            self.VAPID_PUBLIC_KEY.strip()
            and self.VAPID_PRIVATE_KEY.strip()
            and self.PERSISTENT_STORE_VERIFIED
        )

    @property
    def persistent_writes_disabled(self) -> bool:
        """Disable misleading feedback writes / stats in production without verified persistence."""
        return self.APP_ENV == "production" and not self.PERSISTENT_STORE_VERIFIED

    def secret_values(self) -> list[str]:
        """Return non-empty secret strings for redaction only; never log or return externally."""
        raw = [
            self.SARVAM_API_KEY,
            self.GNANI_API_KEY,
            self.GROQ_API_KEY,
            self.DATA_GOV_IN_API_KEY,
            self.VAPID_PRIVATE_KEY,
            self.WHATSAPP_META_APP_SECRET,
            self.WHATSAPP_META_ACCESS_TOKEN,
            self.WHATSAPP_META_VERIFY_TOKEN,
            self.WHATSAPP_TWILIO_AUTH_TOKEN,
            self.WHATSAPP_HASH_SALT,
            self.WHATSAPP_PHONE_HASH_SALT,
            self.SENTRY_DSN,
            self.EXPERT_REVIEW_TOKEN,
            self.CDSE_CLIENT_SECRET,
            self.DATASTORE_CLIENT_SECRET,
            self.DATASTORE_REFRESH_TOKEN,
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


def validate_whatsapp_fail_closed(settings: Settings) -> None:
    """Fail closed when WHATSAPP_ENABLED=true lacks creds, signing keys, or prod persistence."""
    if not settings.WHATSAPP_ENABLED:
        return
    if settings.APP_ENV == "production" and not settings.PERSISTENT_STORE_VERIFIED:
        raise RuntimeError(
            "Refusing to start: WHATSAPP_ENABLED=true in APP_ENV=production requires "
            "PERSISTENT_STORE_VERIFIED=true (cost counter, opt-outs, idempotency, and sessions "
            "must use the verified persistent storage adapter) for provider "
            f"{settings.WHATSAPP_PROVIDER!r}."
        )
    if settings.WHATSAPP_SEND_IMAGES and len(settings.WHATSAPP_MEDIA_SIGNING_SECRET.strip()) < 32:
        raise RuntimeError(
            "Refusing to start: WHATSAPP_ENABLED=true with WHATSAPP_SEND_IMAGES=true requires "
            "WHATSAPP_MEDIA_SIGNING_SECRET of at least 32 characters (no fallback to WHATSAPP_HASH_SALT)."
        )
    missing: list[str] = []
    if settings.WHATSAPP_PROVIDER == "twilio":
        if not settings.WHATSAPP_TWILIO_ACCOUNT_SID.strip():
            missing.append("WHATSAPP_TWILIO_ACCOUNT_SID")
        if not settings.WHATSAPP_TWILIO_AUTH_TOKEN.strip():
            missing.append("WHATSAPP_TWILIO_AUTH_TOKEN")
        if not settings.WHATSAPP_TWILIO_FROM.strip():
            missing.append("WHATSAPP_TWILIO_FROM")
    else:
        if not settings.WHATSAPP_META_APP_SECRET.strip():
            missing.append("WHATSAPP_META_APP_SECRET")
        if not settings.WHATSAPP_META_ACCESS_TOKEN.strip():
            missing.append("WHATSAPP_META_ACCESS_TOKEN")
        if not settings.WHATSAPP_META_PHONE_NUMBER_ID.strip():
            missing.append("WHATSAPP_META_PHONE_NUMBER_ID")
        if not settings.WHATSAPP_META_VERIFY_TOKEN.strip():
            missing.append("WHATSAPP_META_VERIFY_TOKEN")
    if missing:
        raise RuntimeError(
            "Refusing to start: WHATSAPP_ENABLED=true for provider "
            f"{settings.WHATSAPP_PROVIDER!r} is missing required credential/signature vars: "
            + ", ".join(missing)
        )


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
    if settings.WHATSAPP_ENABLED:
        expected_url = (
            f"{settings.WHATSAPP_PUBLIC_BASE_URL.strip().rstrip('/')}/v1/whatsapp/webhook"
            if settings.WHATSAPP_PUBLIC_BASE_URL.strip()
            else settings.WHATSAPP_TWILIO_WEBHOOK_URL.strip()
        )
        logger.info(
            "WhatsApp webhook signature expects URL=%s (provider=%s, sandbox=%s)",
            expected_url or "<UNCONFIGURED>",
            settings.WHATSAPP_PROVIDER,
            settings.WHATSAPP_SANDBOX,
        )
        if not settings.WHATSAPP_PHONE_HASH_SALT.strip():
            msg = (
                "WHATSAPP_ENABLED=true but WHATSAPP_PHONE_HASH_SALT is missing: "
                "using ephemeral per-process salt (sessions will reset on restart)."
            )
            logger.warning(msg)
            warnings.append(msg)
        if settings.WHATSAPP_PROVIDER == "twilio":
            optional_features.extend(
                [
                    (
                        "WHATSAPP_TWILIO_ACCOUNT_SID",
                        settings.WHATSAPP_TWILIO_ACCOUNT_SID,
                        "Twilio WhatsApp send disabled",
                    ),
                    (
                        "WHATSAPP_TWILIO_AUTH_TOKEN",
                        settings.WHATSAPP_TWILIO_AUTH_TOKEN,
                        "Twilio webhook verification disabled",
                    ),
                    (
                        "WHATSAPP_TWILIO_FROM",
                        settings.WHATSAPP_TWILIO_FROM,
                        "Twilio WhatsApp sender missing",
                    ),
                ]
            )
        else:
            optional_features.extend(
                [
                    (
                        "WHATSAPP_META_APP_SECRET",
                        settings.WHATSAPP_META_APP_SECRET,
                        "Meta webhook verification disabled",
                    ),
                    (
                        "WHATSAPP_META_ACCESS_TOKEN",
                        settings.WHATSAPP_META_ACCESS_TOKEN,
                        "Meta WhatsApp send disabled",
                    ),
                    (
                        "WHATSAPP_META_PHONE_NUMBER_ID",
                        settings.WHATSAPP_META_PHONE_NUMBER_ID,
                        "Meta WhatsApp sender missing",
                    ),
                    (
                        "WHATSAPP_META_VERIFY_TOKEN",
                        settings.WHATSAPP_META_VERIFY_TOKEN,
                        "Meta webhook challenge disabled",
                    ),
                ]
            )
    if settings.SATELLITE_NDVI_ENABLED:
        optional_features.extend(
            [
                (
                    "CDSE_CLIENT_ID",
                    settings.CDSE_CLIENT_ID,
                    "CDSE Sentinel-2 NDVI OAuth client ID missing",
                ),
                (
                    "CDSE_CLIENT_SECRET",
                    settings.CDSE_CLIENT_SECRET,
                    "CDSE Sentinel-2 NDVI OAuth client secret missing",
                ),
            ]
        )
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
