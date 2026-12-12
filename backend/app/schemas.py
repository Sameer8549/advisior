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


class CropFactorBreakdown(BaseModel):
    factor: Literal["soil", "season", "rain", "water"]
    weight_pct: int = Field(..., ge=0, le=100)
    match: Literal["best", "ok", "mismatch"]
    score_points: float = Field(..., ge=0.0, le=100.0)
    max_points: float = Field(..., ge=0.0, le=100.0)


class CropScoreBreakdown(BaseModel):
    rule_score: float = Field(..., ge=0.0, le=100.0)
    ml_delta: float = Field(0.0, ge=-10.0, le=10.0)
    final_score: float = Field(..., ge=0.0, le=100.0)
    factors: list[CropFactorBreakdown]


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
    breakdown: CropScoreBreakdown | None = None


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


class HourlyWeatherPoint(BaseModel):
    time: str
    precipitation_mm: float | None = None
    temperature_c: float | None = None
    wind_speed_kmh: float | None = None
    soil_moisture_0_1cm: float | None = None
    soil_moisture_1_3cm: float | None = None
    et0_mm: float | None = None


class DailyWeatherSummary(BaseModel):
    date: str
    temp_max_c: float | None = None
    temp_min_c: float | None = None
    precipitation_sum_mm: float | None = None
    precipitation_prob_pct: float | None = None
    wind_speed_max_kmh: float | None = None
    et0_sum_mm: float | None = None
    soil_moisture_mean: float | None = None


class WeatherResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    latitude: float
    longitude: float
    timezone: str = "auto"
    daily: list[DailyWeatherSummary] = Field(default_factory=list)
    hourly: list[HourlyWeatherPoint] = Field(default_factory=list)
    fetched_at: str
    cached: bool = False
    cache_age_seconds: float = 0.0
    source: str = "Open-Meteo"
    attribution: str = "Weather data by Open-Meteo.com (https://open-meteo.com)"
    detail: str = ""


class OutlookResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    latitude: float
    longitude: float
    season: Season
    rain_level: RainLevel | None = None
    mean_precipitation_mm: float | None = None
    years_sampled: int = 0
    year_range: str = ""
    thresholds_mm: dict[str, float] = Field(default_factory=dict)
    fetched_at: str
    cached: bool = False
    cache_age_seconds: float = 0.0
    source: str = "Open-Meteo Historical Archive (ERA5)"
    attribution: str = "Historical climate archive by Open-Meteo.com (https://open-meteo.com)"
    detail: str = ""


DayAdviceStatus = Literal["good", "wait", "avoid"]
FarmActivity = Literal["sowing", "irrigation", "spraying", "harvest"]


class ActivityAdvice(BaseModel):
    action: FarmActivity
    status: DayAdviceStatus
    reason_key: str
    reason: str


class DayAlert(BaseModel):
    code: Literal["heavy_rain", "heat", "strong_wind"]
    severity: Literal["warning", "watch"]
    reason_key: str
    message: str


class AdvisorDay(BaseModel):
    date: str
    precipitation_sum_mm: float | None = None
    temp_max_c: float | None = None
    wind_speed_max_kmh: float | None = None
    soil_moisture_mean: float | None = None
    et0_sum_mm: float | None = None
    activities: list[ActivityAdvice] = Field(default_factory=list)
    alerts: list[DayAlert] = Field(default_factory=list)


class AdvisorDaysResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    latitude: float
    longitude: float
    crop: str | None = None
    locale: LangCode = "en"
    days: list[AdvisorDay] = Field(default_factory=list)
    thresholds_verification: str = "TODO-VERIFY"
    thresholds_source: str = ""
    fetched_at: str
    cached: bool = False
    cache_age_seconds: float = 0.0
    source: str = "Open-Meteo Forecast + Advisior Deterministic Day Rules"
    detail: str = ""


class MspVariant(BaseModel):
    variety: str
    msp: float


class MspInfo(BaseModel):
    crop_id: str
    commodity_label: str
    season: str
    year: str
    unit: str = "INR/quintal"
    msp: float
    variants: list[MspVariant] = Field(default_factory=list)
    price_type: Literal["MSP", "FRP"] = "MSP"
    source_url: str
    verification: str = "TODO-VERIFY"


class MandiPriceRecord(BaseModel):
    state: str
    district: str
    market: str
    commodity: str
    variety: str = ""
    grade: str = ""
    arrival_date: str
    min_price: float | None = None
    max_price: float | None = None
    modal_price: float | None = None
    unit: str = "INR/quintal"
    distance_km: float | None = None
    price_label: str = "Latest price"


class MandiPricesResponse(BaseModel):
    status: Literal["ok", "empty", "unavailable"]
    state: str
    district: str = ""
    query_commodity: str = ""
    mapped_commodities: list[str] = Field(default_factory=list)
    records: list[MandiPriceRecord] = Field(default_factory=list)
    msp: MspInfo | None = None
    historical_supported: bool = False
    trend_note: str = ""
    fetched_at: str
    cached: bool = False
    cache_age_seconds: float = 0.0
    source: str = "data.gov.in Agmarknet (resource 9ef84268-d588-465a-a308-a864a43d0070)"
    detail: str = ""


class AskCropContext(BaseModel):
    crop_id: str | None = Field(default=None, max_length=40)
    crop_name: str | None = Field(default=None, max_length=80)
    soil: SoilType | None = None
    season: Season | None = None
    rain: RainLevel | None = None
    water: WaterSource | None = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    lang: LangCode | None = None
    ui_lang: LangCode = "en"
    lat: float = Field(default=12.9716, ge=-90.0, le=90.0)
    lon: float = Field(default=77.5946, ge=-180.0, le=180.0)
    state: str = "Karnataka"
    district: str = "Bengaluru"
    season: Season = Season.KHARIF
    tts: bool = False
    context: AskCropContext | None = None


class AskSafetyDecision(BaseModel):
    decision: Literal["in_scope", "refuse", "escalate"]
    category: Literal[
        "crops",
        "weather",
        "schemes",
        "mandi",
        "dosing",
        "medical",
        "legal_loan",
        "price_prediction",
        "politics",
        "injection",
        "out_of_scope",
    ]
    reason: str


class AskCitation(BaseModel):
    id: str
    title: str
    source: str
    url: str


class AskResult(BaseModel):
    answer: str
    language: LangCode
    detected_language: LangCode
    safety_decision: Literal["in_scope", "refuse", "escalate"]
    safety_category: str
    grounded: bool
    refused: bool = False
    escalated: bool = False
    degraded: bool = False
    fallback_to_english: bool = False
    regenerated: bool = False
    citations: list[AskCitation] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    helpline: str = "1800-180-1551"
    latency_ms: float = 0.0
    request_id: str = ""
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)
    audio_base64: str | None = None
    audio_content_type: str | None = None


class AskDiagnosticsResponse(BaseModel):
    debug_enabled: bool = True
    kb_chunks: int
    last_request_id: str | None = None
    groq_configured: bool
    sarvam_configured: bool
    trends_tool_enabled: bool
    stages: dict[str, str] = Field(default_factory=dict)
    stage_timings_ms: dict[str, float] = Field(default_factory=dict)


class MandiMarketsResponse(BaseModel):
    status: Literal["ok", "empty", "unavailable"]
    state: str
    district: str = ""
    markets: list[str] = Field(default_factory=list)
    count: int = 0
    fetched_at: str
    cached: bool = False
    cache_age_seconds: float = 0.0
    source: str = "data.gov.in Agmarknet (resource 9ef84268-d588-465a-a308-a864a43d0070)"
    detail: str = ""


class SoilCardUncertainField(BaseModel):
    field: Literal["n", "p", "k", "ph", "ec", "organic_carbon"]
    reason: Literal["missing", "out_of_range", "low_confidence"]
    detail: str


class SoilCardParseResponse(BaseModel):
    status: Literal["ok", "partial", "unavailable"]
    fallback: Literal["manual"] | None = None
    fallback_reason: str | None = None
    language: LangCode = "en"
    n: float | None = Field(default=None, ge=0.0, le=2000.0)
    p: float | None = Field(default=None, ge=0.0, le=500.0)
    k: float | None = Field(default=None, ge=0.0, le=2000.0)
    ph: float | None = Field(default=None, ge=3.0, le=10.0)
    ec: float | None = Field(default=None, ge=0.0, le=30.0)
    organic_carbon: float | None = Field(default=None, ge=0.0, le=10.0)
    card_recommendations: list[str] = Field(default_factory=list)
    recommendations_label: str = "from your card"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    uncertain_fields: list[SoilCardUncertainField] = Field(default_factory=list)
    source: str = "Sarvam Vision (POST /doc-ai/v1/job/parse)"
    fetched_at: str
    in_memory_only: bool = True


class SavedFieldCreate(BaseModel):
    anonymous_id: str = Field(..., min_length=6, max_length=64)
    field_label: str = Field(default="Saved Field", min_length=1, max_length=64)
    soil: SoilType
    season: Season
    rain: RainLevel
    water: WaterSource
    crop_id: str = Field(..., min_length=1, max_length=40)
    lat: float = Field(default=12.9716, ge=-90.0, le=90.0)
    lon: float = Field(default=77.5946, ge=-180.0, le=180.0)
    sowing_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class SavedFieldOut(BaseModel):
    id: str
    anonymous_id: str
    field_label: str
    soil: SoilType
    season: Season
    rain: RainLevel
    water: WaterSource
    crop_id: str
    lat_round: float
    lon_round: float
    sowing_date: str | None = None
    created_at: str


class PlannerResponse(BaseModel):
    crop_id: str
    crop_name: str
    season: Season
    sowing_window_label: str
    sowing_months: list[int] = Field(default_factory=list)
    duration_days_min: int
    duration_days_max: int
    duration_label: str
    sowing_date: str
    expected_harvest_start: str
    expected_harvest_end: str
    verification: str = "TODO-VERIFY"
    rules_source: str = "crops.json"
    forecast_status: Literal["ok", "unavailable"]
    forecast_days: list[dict[str, object]] = Field(default_factory=list)
    alerts: list[dict[str, object]] = Field(default_factory=list)
    fetched_at: str
    source: str


class PlannerIcsRequest(BaseModel):
    crop_id: str = Field(..., min_length=1, max_length=40)
    season: Season = Season.KHARIF
    sowing_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    lat: float = Field(default=12.9716, ge=-90.0, le=90.0)
    lon: float = Field(default=77.5946, ge=-180.0, le=180.0)
    lang: LangCode = "en"
    field_label: str = Field(default="Crop Advisor Field", min_length=1, max_length=64)


class PushKeys(BaseModel):
    p256dh: str = Field(..., min_length=8, max_length=512)
    auth: str = Field(..., min_length=8, max_length=512)


class PushSubscribeRequest(BaseModel):
    anonymous_id: str = Field(..., min_length=6, max_length=64)
    endpoint: str = Field(..., min_length=12, max_length=1024)
    keys: PushKeys
    lat: float = Field(default=12.9716, ge=-90.0, le=90.0)
    lon: float = Field(default=77.5946, ge=-180.0, le=180.0)
    crop_id: str = Field(default="ragi", min_length=1, max_length=40)
    season: Season = Season.KHARIF
    lang: LangCode = "en"


class PushUnsubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=12, max_length=1024)


class PushStatusResponse(BaseModel):
    push_enabled: bool
    vapid_configured: bool
    vapid_public_key: str
    persistent_store_verified: bool
    storage_backend: str
    data_loss_risk: bool
    ios_pwa_note: str
    disabled_reason: str
    subscriptions_count: int = 0


class FeedbackRequest(BaseModel):
    anonymous_id: str = Field(..., min_length=6, max_length=64)
    rating: int = Field(..., ge=1, le=5)
    helpful: bool
    crop_id: str | None = Field(default=None, max_length=40)
    lang: LangCode = "en"
    category: Literal["recommendation", "voice", "weather", "mandi", "soil_card", "ask", "general"] = (
        "general"
    )


class FeedbackResponse(BaseModel):
    ok: bool = True
    id: str
    created_at: str


class StatsResponse(BaseModel):
    persistence_backend: str
    persistent_store_verified: bool
    data_loss_risk: bool
    total_feedback: int
    helpful_count: int
    average_rating: float | None = None
    saved_fields_count: int
    push_subscriptions_count: int
    feedback_by_lang: dict[str, int] = Field(default_factory=dict)
    top_crops: list[dict[str, object]] = Field(default_factory=list)


class ShareTextResponse(BaseModel):
    crop_id: str
    crop_name: str
    language: LangCode
    text: str
    source: str = "crops.json + Localized Rules"


class KvkDirectoryResponse(BaseModel):
    status: Literal["directory_only"] = "directory_only"
    open_dataset_available: bool = False
    directory_url: str = "https://kvk.icar.gov.in/"
    portal_name: str = "ICAR Krishi Vigyan Kendra Knowledge Network Portal"
    language: LangCode
    message: str
    source: str = "https://kvk.icar.gov.in/"
