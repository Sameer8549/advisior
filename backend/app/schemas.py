"""Pydantic v2 request/response schemas and domain enums."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field

SUPPORTED_LANGS = ("en", "kn", "hi", "te", "ta")
LangCode = Literal["en", "kn", "hi", "te", "ta"]


def _normalize_enum_token(value: object, aliases: dict[str, str]) -> object:
    if not isinstance(value, str):
        return value
    cleaned = value.strip().lower()
    return aliases.get(cleaned, cleaned)


_SOIL_ALIASES = {
    "black soil": "black",
    "black / regur": "black",
    "regur": "black",
    "red soil": "red",
    "alluvial soil": "alluvial",
    "sandy soil": "sandy",
    "laterite soil": "laterite",
    "clay soil": "clay",
}
_SEASON_ALIASES: dict[str, str] = {}
_RAIN_ALIASES = {
    "low (<400mm)": "low",
    "below 400 mm": "low",
    "medium (400-800)": "medium",
    "400 - 800 mm": "medium",
    "high (>800)": "high",
    "above 800 mm": "high",
}
_WATER_ALIASES = {
    "rainfed only": "rainfed",
    "tank or pond": "tank",
    "drip or sprinkler": "drip",
}


class SoilType(StrEnum):
    BLACK = "black"
    RED = "red"
    ALLUVIAL = "alluvial"
    SANDY = "sandy"
    LATERITE = "laterite"
    CLAY = "clay"


class Season(StrEnum):
    KHARIF = "kharif"
    RABI = "rabi"
    ZAID = "zaid"


class RainLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class WaterSource(StrEnum):
    RAINFED = "rainfed"
    BOREWELL = "borewell"
    CANAL = "canal"
    TANK = "tank"
    DRIP = "drip"


NormalizedSoil = Annotated[SoilType, BeforeValidator(lambda v: _normalize_enum_token(v, _SOIL_ALIASES))]
NormalizedSeason = Annotated[Season, BeforeValidator(lambda v: _normalize_enum_token(v, _SEASON_ALIASES))]
NormalizedRain = Annotated[RainLevel, BeforeValidator(lambda v: _normalize_enum_token(v, _RAIN_ALIASES))]
NormalizedWater = Annotated[WaterSource, BeforeValidator(lambda v: _normalize_enum_token(v, _WATER_ALIASES))]


class SoilCardInput(BaseModel):
    """Optional soil test readings extracted from a Soil Health Card."""

    n: float = Field(..., ge=0.0, le=1000.0, description="Nitrogen (kg/ha)")
    p: float = Field(..., ge=0.0, le=1000.0, description="Phosphorus (kg/ha)")
    k: float = Field(..., ge=0.0, le=1000.0, description="Potassium (kg/ha)")
    ph: float = Field(..., ge=0.0, le=14.0, description="Soil pH")


class RecommendRequest(BaseModel):
    """Input payload for POST /v1/recommend."""

    soil: NormalizedSoil
    season: NormalizedSeason
    rain: NormalizedRain
    water: NormalizedWater
    locale: LangCode = "en"
    soil_card: SoilCardInput | None = None


class CropFact(BaseModel):
    icon: Literal["calendar", "clock", "water"]
    label: str
    value: str


class CropResult(BaseModel):
    """Exact CropResult shape consumed by frontend/src/App.tsx."""

    name: str
    local: dict[LangCode, str]
    tone: str
    score: int = Field(..., ge=1, le=5)
    fit: str
    reason: str
    facts: list[CropFact]
    why: list[str]
    warning: str
    sowing: tuple[int, int]
    water: str
    duration: str
    risk: str


class ExcludedCrop(BaseModel):
    crop: str
    name: str
    reason_code: str
    reason: str


class SourceInfo(BaseModel):
    name: str
    verification: str
    source: str


class RecommendResponse(BaseModel):
    recommendations: list[CropResult]
    excluded: list[ExcludedCrop]
    improve: list[str]
    no_strong_match: bool
    ml_used: bool
    rules_version: str
    sources: list[SourceInfo]


class VoiceTranscribeResponse(BaseModel):
    transcript: str | None = None
    lang: LangCode | None = None
    provider: str
    latency_ms: float = 0.0
    fallback_used: bool = False
    low_confidence: bool = False
    fallback: Literal["tiles"] | None = None
    format_rejected: bool = False
    detail: str = ""


class VoiceSpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2500)
    lang: LangCode = "en"
    voice: str | None = None
    stream: bool = False


class VoiceSpeakResponse(BaseModel):
    provider: str
    audio_base64: str | None = None
    content_type: str = "audio/wav"
    cached: bool = False
    cache_age_seconds: float = 0.0
    latency_ms: float = 0.0
    fallback_used: bool = False
    fallback: Literal["browser"] | None = None
    detail: str = ""


class VoiceUnderstandRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=1000)
    lang: LangCode = "en"


class LlmExtractedIntent(BaseModel):
    soil: SoilType | None = None
    season: Season | None = None
    rain: RainLevel | None = None
    water: WaterSource | None = None
    unknown_fields: list[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)


class VoiceUnderstandResponse(BaseModel):
    soil: SoilType | None = None
    season: Season | None = None
    rain: RainLevel | None = None
    water: WaterSource | None = None
    unknown_fields: list[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    needs_confirmation: bool
    disagreements: list[str] = Field(default_factory=list)
    synonym_matches: dict[str, list[str]] = Field(default_factory=dict)
    provider: str
    fallback_used: bool = False
    latency_ms: float = 0.0
