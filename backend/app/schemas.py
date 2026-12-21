"""Pydantic v2 request/response schemas and domain enums."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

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


NutrientRating = Literal["low", "medium", "high"]


class SoilTest(BaseModel):
    """Soil test parameters extracted from a Soil Health Card or entered manually."""

    ph: float | None = Field(None, ge=3.0, le=11.0, description="Soil pH (1:2.5 suspension)")
    ec: float | None = Field(None, ge=0.0, le=20.0, description="Electrical conductivity in dS/m")
    oc: float | None = Field(None, ge=0.0, le=5.0, description="Organic Carbon %")
    n: float | None = Field(None, ge=0.0, le=1000.0, description="Available Nitrogen in kg/ha")
    p: float | None = Field(None, ge=0.0, le=500.0, description="Available Phosphorus in kg/ha")
    k: float | None = Field(None, ge=0.0, le=1500.0, description="Available Potassium in kg/ha")
    n_rating: NutrientRating | None = Field(None, description="Nitrogen rating low/medium/high")
    p_rating: NutrientRating | None = Field(None, description="Phosphorus rating low/medium/high")
    k_rating: NutrientRating | None = Field(None, description="Potassium rating low/medium/high")
    micronutrients: dict[str, str | float] | None = Field(
        None, description="Micronutrient ratings or values e.g. zn, fe, mn, cu, b, s"
    )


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
    soil_test: SoilTest | None = None


class CropFact(BaseModel):
    icon: Literal["calendar", "clock", "water"]
    label: str
    value: str


class CropFactorBreakdown(BaseModel):
    factor: Literal["soil", "season", "rain", "water", "soil_test"]
    weight_pct: int = Field(..., ge=0, le=100)
    match: Literal["best", "ok", "mismatch"]
    score_points: float = Field(..., ge=0.0, le=100.0)
    max_points: float = Field(..., ge=0.0, le=100.0)


class CropScoreBreakdown(BaseModel):
    rule_score: float = Field(..., ge=0.0, le=100.0)
    ml_delta: float = Field(0.0, ge=-10.0, le=10.0)
    final_score: float = Field(..., ge=0.0, le=100.0)
    factors: list[CropFactorBreakdown]


class SoilTestEffect(BaseModel):
    """Effect of soil test on crop recommendations."""

    crop_id: str
    crop_name: str
    original_rank: int = Field(..., ge=1)
    new_rank: int = Field(..., ge=1)
    original_score: int = Field(..., ge=1, le=5)
    new_score: int = Field(..., ge=1, le=5)
    original_rule_score: float = Field(..., ge=0.0, le=100.0)
    new_rule_score: float = Field(..., ge=0.0, le=100.0)
    score_delta: float = Field(..., description="Change in 0-100 score due to soil test")
    reasons: list[str] = Field(default_factory=list, description="Reason codes for change")
    reasons_text: list[str] = Field(default_factory=list, description="Plain human-readable reasons")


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
    soil_test_effect: list[SoilTestEffect] | None = None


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
    request_id: str | None = None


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
    retry_after_seconds: int | None = None
    latency_ms: float = 0.0
    fallback_used: bool = False
    fallback: Literal["browser"] | None = None
    detail: str = ""
    request_id: str | None = None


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
    retry_after_seconds: int | None = None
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
    retry_after_seconds: int | None = None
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
    retry_after_seconds: int | None = None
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
    retry_after_seconds: int | None = None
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
    retry_after_seconds: int | None = None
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
    soil_type: SoilType | None = Field(default=None, description="Optional soil type detected from card text")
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
    stage_override: Literal["germination", "vegetative", "flowering", "fill", "maturity"] | None = None
    soil_test: SoilTest | None = None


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
    stage_override: Literal["germination", "vegetative", "flowering", "fill", "maturity"] | None = None
    soil_test: SoilTest | None = None
    created_at: str


GrowthStageName = Literal["germination", "vegetative", "flowering", "fill", "maturity"]
FieldActionStatus = Literal["done", "snoozed", "dismissed"]


class FieldStageUpdate(BaseModel):
    stage_override: GrowthStageName | None = None
    sowing_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class FieldActionStateRequest(BaseModel):
    action_key: str = Field(..., min_length=2, max_length=64)
    status: FieldActionStatus
    snooze_until: str | None = None


class FieldActionStateOut(BaseModel):
    field_id: str
    action_key: str
    status: FieldActionStatus
    snooze_until: str | None = None
    updated_at: str


class FieldSeasonHistoryCreate(BaseModel):
    anonymous_id: str = Field(..., min_length=6, max_length=64)
    crop_id: str = Field(..., min_length=1, max_length=40)
    season: Season
    sowing_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    harvest_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    outcome_rating: Literal["good", "average", "poor"]
    notes_short: str = Field(default="", max_length=240)


class FieldSeasonHistoryOut(BaseModel):
    id: str
    field_id: str
    anonymous_id: str
    crop_id: str
    season: Season
    sowing_date: str | None = None
    harvest_date: str | None = None
    outcome_rating: Literal["good", "average", "poor"]
    notes_short: str = ""
    created_at: str


class FieldGrowthStageSpan(BaseModel):
    id: GrowthStageName
    start_day: int
    end_day: int


class FieldTodayAction(BaseModel):
    key: str
    category: Literal[
        "alert",
        "irrigation",
        "spraying",
        "harvest",
        "field_work",
    ]
    priority: int
    severity: Literal["alert", "action", "info"]
    title: str
    reason: str
    data_points: dict[str, float | int | str | None] = Field(default_factory=dict)
    source: str = "Open-Meteo 7-day forecast"
    fetched_at: str = ""
    cached: bool = False
    cache_age_seconds: float = 0.0
    retry_after_seconds: int | None = None
    verification: str = "TODO-VERIFY"
    threshold_source: str = ""


class FieldTodayResponse(BaseModel):
    field_id: str
    field_label: str
    crop_id: str
    season: Season
    lang: LangCode = "en"
    sowing_date: str | None = None
    days_since_sowing: int | None = None
    stage: GrowthStageName | None = None
    stage_source: Literal["computed_from_sowing_date", "farmer_override", "missing_sowing_date"]
    stage_override: GrowthStageName | None = None
    stages: list[FieldGrowthStageSpan] = Field(default_factory=list)
    stage_verification: str = "TODO-VERIFY"
    harvest_checkin_due: bool = False
    forecast_status: Literal["ok", "unavailable"]
    forecast_fetched_at: str = ""
    forecast_cached: bool = False
    forecast_cache_age_seconds: float = 0.0
    actions: list[FieldTodayAction] = Field(default_factory=list)
    past_seasons: list[FieldSeasonHistoryOut] = Field(default_factory=list)
    push_digest_enabled: bool = False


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
    stored: bool = True
    id: str
    created_at: str
    note: str | None = None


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


BlockStatus = Literal["ok", "empty", "partial", "unavailable", "rate_limited"]


class InsightsRequest(BaseModel):
    """Input payload for POST /v1/insights."""

    crop_id: str = Field(..., min_length=1, max_length=40)
    lat: float = Field(default=12.9716, ge=-90.0, le=90.0)
    lon: float = Field(default=77.5946, ge=-180.0, le=180.0)
    state: str = Field(default="Karnataka", min_length=1, max_length=64)
    district: str = Field(default="Bengaluru", min_length=1, max_length=64)
    season: NormalizedSeason = Season.KHARIF
    soil: NormalizedSoil = SoilType.BLACK
    soil_test: SoilTest | None = None
    locale: LangCode = "en"


class CropRainfallNeed(BaseModel):
    min_mm: float
    max_mm: float
    verification: str = "TODO-VERIFY"
    source: str = ""


class SeasonalRainPoint(BaseModel):
    year: int
    total_mm: float
    adequacy: Literal["short", "adequate", "excess"]


class MonthlyRainYearPoint(BaseModel):
    year: int
    total_mm: float


class MonthlyRainSummary(BaseModel):
    month: int
    mean_mm: float
    wet_years: int = 0
    total_years: int = 0
    years: list[MonthlyRainYearPoint] = Field(default_factory=list)


class RainAdequacyCounts(BaseModel):
    adequate_seasons: int = 0
    short_seasons: int = 0
    excess_seasons: int = 0
    total_seasons: int = 0


class RainHistoryBlock(BaseModel):
    status: BlockStatus
    detail: str = ""
    grid_resolution: str = "ERA5-Land (~9 km / ~0.1 deg) / ERA5 (~25 km) daily reanalysis"
    archive_lat: float | None = None
    archive_lon: float | None = None
    season: Season
    season_months: list[int] = Field(default_factory=list)
    year_range: str = ""
    years_total: int = 0
    mean_mm: float | None = None
    percentiles_mm: dict[str, float] = Field(default_factory=dict)
    crop_need_mm: CropRainfallNeed | None = None
    adequacy: RainAdequacyCounts = Field(default_factory=RainAdequacyCounts)
    seasons: list[SeasonalRainPoint] = Field(default_factory=list)
    monthly: list[MonthlyRainSummary] = Field(default_factory=list)
    cached: bool = False
    cache_age_seconds: float = 0.0
    retry_after_seconds: int | None = None


class SeasonalDrySpellPoint(BaseModel):
    year: int
    max_consecutive_dry_days: int
    exceeded_tolerance: bool = False


class DrySpellsBlock(BaseModel):
    status: BlockStatus
    detail: str = ""
    threshold_mm: float = 2.5
    tolerance_days: int | None = None
    tolerance_verification: str = "TODO-VERIFY"
    tolerance_source: str = ""
    exceeded_seasons: int = 0
    total_seasons: int = 0
    retry_after_seconds: int | None = None
    distribution_days: dict[str, float] = Field(default_factory=dict)
    seasons: list[SeasonalDrySpellPoint] = Field(default_factory=list)


class YieldYearPoint(BaseModel):
    year: int
    area_ha: float
    production_tonnes: float
    yield_kg_ha: float


class YieldRecordSummary(BaseModel):
    year: int
    yield_kg_ha: float
    area_ha: float | None = None
    production_tonnes: float | None = None


class SpearmanCorrelation(BaseModel):
    rho: float | None = None
    n: int = 0
    label: str = "association, not cause"
    note: str = ""


class YieldInsightsBlock(BaseModel):
    status: BlockStatus
    detail: str = ""
    scope: Literal["district", "state", "none"] = "none"
    normalized_state: str = ""
    normalized_district: str = ""
    matched_season: str = ""
    fallback_reason: str = ""
    unit: str = "kg/ha"
    latest_year: YieldRecordSummary | None = None
    moving_avg_5y_kg_ha: float | None = None
    linear_trend_pct_per_year: float | None = None
    n_years: int = 0
    variability_cv_pct: float | None = None
    best_year: YieldRecordSummary | None = None
    worst_year: YieldRecordSummary | None = None
    spearman_vs_rain: SpearmanCorrelation | None = None
    series: list[YieldYearPoint] = Field(default_factory=list)


class MspHistoryPoint(BaseModel):
    year: str
    price: float
    grade: str = ""
    price_type: str = "MSP"
    unit: str = "INR/quintal"


class LatestMandiSnapshot(BaseModel):
    status: Literal["ok", "empty", "unavailable"]
    market: str = ""
    district: str = ""
    commodity: str = ""
    arrival_date: str = ""
    modal_price: float | None = None
    min_price: float | None = None
    max_price: float | None = None
    unit: str = "INR/quintal"
    source: str = ""
    fetched_at: str = ""
    detail: str = ""


class PriceInsightsBlock(BaseModel):
    status: BlockStatus
    detail: str = ""
    forecast_supported: bool = False
    msp_verification: str = "TODO-VERIFY"
    msp_source_url: str = ""
    msp_history: list[MspHistoryPoint] = Field(default_factory=list)
    latest_mandi: LatestMandiSnapshot | None = None


class SoilHorizonItem(BaseModel):
    horizon: str
    depth_cm: str
    texture: str
    colour: str
    drainage: str


class CropRootDepth(BaseModel):
    min: float
    max: float
    typical: float
    verification: str = "TODO-VERIFY"
    source: str = ""


class SoilDepthMetric(BaseModel):
    depth_cm: str
    variable: str
    current: float | None = None
    mean_7d: float | None = None
    unit: str


class SoilGridQuantileValue(BaseModel):
    mean: float | None = None
    q05: float | None = None
    q95: float | None = None
    unit: str
    measured: bool = False


class SoilGridDepthEstimate(BaseModel):
    depth_cm: str
    properties: dict[str, SoilGridQuantileValue] = Field(default_factory=dict)


class SoilTileCandidate(BaseModel):
    soil: SoilType
    score: float
    confidence: Literal["high", "medium", "low"]


class SoilEstimateResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    detail: str = ""
    notice: str = "Estimated from a global map, not a lab test"
    lat: float
    lon: float
    grid_lat: float | None = None
    grid_lon: float | None = None
    distance_km: float | None = None
    grid_resolution_deg: float | None = None
    texture_class: str = ""
    topsoil_texture_pct: dict[str, float] = Field(default_factory=dict)
    suggested_soil: SoilType | None = None
    confidence: Literal["high", "medium", "low"] | None = None
    confidence_score: float | None = None
    uncertainty_summary: str = ""
    alternatives: list[SoilTileCandidate] = Field(default_factory=list)
    depths: list[SoilGridDepthEstimate] = Field(default_factory=list)
    mapping_verification: str = "TODO-VERIFY"
    mapping_source: str = ""
    source_name: str = "ISRIC SoilGrids 2.0"
    licence: str = "CC BY 4.0"
    attribution: str = ""
    fetched_at: str


class SoilProfileBlock(BaseModel):
    status: BlockStatus
    detail: str = ""
    soil_type: SoilType
    typical_label: str = "typical"
    profile_verification: str = "TODO-VERIFY"
    profile_source: str = ""
    order_label: str = ""
    drainage: str = ""
    horizons: list[SoilHorizonItem] = Field(default_factory=list)
    crop_root_depth_cm: CropRootDepth | None = None
    moisture_layers: list[SoilDepthMetric] = Field(default_factory=list)
    temperature_layers: list[SoilDepthMetric] = Field(default_factory=list)
    soil_test_summary: dict[str, object] | None = None
    soilgrids_depths: list[SoilGridDepthEstimate] = Field(default_factory=list)
    soilgrids_notice: str = ""


class InsightTakeaway(BaseModel):
    key: str
    params: dict[str, str | int | float] = Field(default_factory=dict)
    severity: Literal["positive", "info", "warning", "caution"] = "info"
    text: str = ""


class InsightProvenance(BaseModel):
    id: str
    label_key: str
    url: str
    period: str
    fetched_at: str
    licence: str
    status: Literal["live", "cached", "static", "expert_review_pending"]


class SeasonRiskDriver(BaseModel):
    """Lightweight SHAP-weighted driver explaining a season-risk prediction."""

    feature: str
    value: float | None = None
    direction: Literal["increases_risk", "decreases_risk"]
    impact: float = Field(..., ge=0.0)
    label_key: str


class SeasonRiskBlock(BaseModel):
    """Below-normal seasonal yield risk estimate with strict abstention & ranking gate."""

    status: Literal["ok", "abstained", "unavailable"]
    reason: str = ""
    probability_below_normal: float | None = Field(default=None, ge=0.0, le=1.0)
    predicted_anomaly_pct: float | None = None
    risk_level: Literal["low", "moderate", "high"] | None = None
    uncertainty_low: float | None = Field(default=None, ge=0.0, le=1.0)
    uncertainty_high: float | None = Field(default=None, ge=0.0, le=1.0)
    reference_year: int | None = None
    model_name: str = ""
    model_version: str = ""
    display_only: bool = True
    beats_baselines_both_validations: bool = False
    drivers: list[SeasonRiskDriver] = Field(default_factory=list)


class IncomeBand(BaseModel):
    """Constant-rupee range band (rounded to nearest Rs 100 for display)."""

    min_inr: int
    median_inr: int
    max_inr: int
    raw_min_inr: int
    raw_median_inr: int
    raw_max_inr: int


class IncomeHistoryYearPoint(BaseModel):
    """One overlapping season of district/state yield paired with official MSP/SMP/FRP."""

    year: int
    season_label: str
    yield_kg_ha: float
    price_inr_per_q: float
    price_type: str
    nominal_gross_inr_per_ha: int
    nominal_gross_inr_per_acre: int
    wpi_index: float | None = None
    real_gross_inr_per_ha: int | None = None
    real_gross_inr_per_acre: int | None = None
    cost_inr_per_ha: int | None = None
    cost_inr_per_acre: int | None = None
    net_inr_per_ha: int | None = None
    net_inr_per_acre: int | None = None


class IncomeHistoryBlock(BaseModel):
    """Historical gross value paid per acre / per ha using matched official yield & price series."""

    status: Literal["ok", "empty", "unavailable"]
    reason: str = ""
    detail: str = ""
    scope: Literal["district", "state", "none"] = "none"
    price_series_used: Literal["msp_history", "fhp", "none"] = "none"
    price_type: str = ""
    price_basis_note: str = ""
    season_alignment_note: str = ""
    year_range: str = ""
    latest_year: int | None = None
    latest_official_yield_year_label: str = ""
    base_year_label: str = ""
    deflator_name: str = ""
    deflator_url: str = ""
    seasons_used: int = 0
    window_size: int = 10
    band_available: bool = False
    gross_band_per_acre: IncomeBand | None = None
    gross_band_per_ha: IncomeBand | None = None
    costs_included: bool = False
    cost_concept: str = ""
    cost_year: int | None = None
    cost_note: str = "costs_not_included"
    net_band_per_acre: IncomeBand | None = None
    net_band_per_ha: IncomeBand | None = None
    latest_reference_msp_year: str = ""
    latest_reference_msp_price: float | None = None
    latest_reference_msp_type: str = ""
    series: list[IncomeHistoryYearPoint] = Field(default_factory=list)
    verification: str = "TODO-VERIFY"
    source_url: str = ""


class InsightsResponse(BaseModel):
    """Multi-block historical & soil-climate insights response."""

    model_config = ConfigDict(populate_by_name=True)

    crop_id: str
    crop_name: str
    state: str
    district: str
    season: Season
    soil: SoilType
    locale: LangCode = "en"
    rain_history: RainHistoryBlock
    dry_spells: DrySpellsBlock
    yield_data: YieldInsightsBlock = Field(..., alias="yield", serialization_alias="yield")
    price: PriceInsightsBlock
    soil_profile: SoilProfileBlock
    season_risk: SeasonRiskBlock | None = None
    income_history: IncomeHistoryBlock | None = None
    takeaways: list[InsightTakeaway] = Field(default_factory=list)
    provenance: list[InsightProvenance] = Field(default_factory=list)
    latency_ms: float = 0.0
    fetched_at: str


class PublicWhatsAppConfig(BaseModel):
    """Non-secret runtime WhatsApp configuration exposed to the web frontend."""

    enabled: bool = False
    mode: Literal["sandbox", "production"] = "production"
    number: str = ""
    prefill: str = ""


class PublicConfigResponse(BaseModel):
    """Public unauthenticated runtime configuration (zero secrets or internal URLs)."""

    whatsapp: PublicWhatsAppConfig = Field(default_factory=PublicWhatsAppConfig)
