"""Pydantic v2 request/response schemas and domain enums."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field


def _normalize_enum_token(value: object, aliases: dict[str, str]) -> object:
    if not isinstance(value, str):
        return value
    cleaned = value.strip().lower()
    return aliases.get(cleaned, cleaned)


_SOIL_ALIASES = {
    "black soil": "black",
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
    locale: Literal["en", "kn", "hi"] = "en"
    soil_card: SoilCardInput | None = None


class CropFact(BaseModel):
    icon: Literal["calendar", "clock", "water"]
    label: str
    value: str


class CropResult(BaseModel):
    """Exact CropResult shape consumed by frontend/src/App.tsx."""

    name: str
    local: dict[Literal["en", "kn", "hi"], str]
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
