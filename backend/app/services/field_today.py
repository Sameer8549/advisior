"""Deterministic daily field actions engine for GET /v1/field/{id}/today.

Design guarantees:
- ZERO LLM usage: all actions come strictly from deterministic weather + growth-stage rules.
- Spraying rules evaluate WEATHER CONDITIONS ONLY (rain & wind); NEVER mention chemicals or doses.
- Thresholds live in Settings (`config.py`) and are marked `TODO-VERIFY` with `DAY_THRESHOLDS_SOURCE`.
- Returns at most 3 prioritised actions after applying Done / active Snooze / Dismiss filters.
- Honest states: missing `sowing_date` returns `stage=None` (never guessed); forecast failure
  returns `forecast_status="unavailable"` with empty actions while preserving stage timeline.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from functools import lru_cache
from typing import Any

from fastapi import HTTPException

from app.config import DATA_DIR, Settings
from app.providers.registry import ProviderRegistry
from app.schemas import (
    DailyWeatherSummary,
    FieldActionStateOut,
    FieldGrowthStageSpan,
    FieldTodayAction,
    FieldTodayResponse,
    GrowthStageName,
    LangCode,
    SavedFieldOut,
    WeatherResponse,
)
from app.services.weather import get_weather

CROPS_PATH = DATA_DIR / "crops.json"

# Strict 5-language deterministic copy (en, kn, hi, te, ta only; zero chemical/dose mentions)
TODAY_COPY: dict[str, dict[str, str]] = {
    "heavy_rain_title": {
        "en": "Heavy rain alert",
        "kn": "ಭಾರಿ ಮಳೆ ಎಚ್ಚರಿಕೆ",
        "hi": "भारी बारिश की चेतावनी",
        "te": "భారీ వర్షం హెచ్చరిక",
        "ta": "கனமழை எச்சரிக்கை",
    },
    "heavy_rain_reason": {
        "en": "{rain} mm rain expected in 24 h. Clear field drains and avoid sowing or spraying.",
        "kn": "24 ಗಂಟೆಗಳಲ್ಲಿ {rain} ಮಿ.ಮೀ. ಮಳೆ ನಿರೀಕ್ಷೆ. ನೀರು ಹರಿಯಲು ಕಾಲುವೆ ತೆರವುಗೊಳಿಸಿ.",
        "hi": "24 घंटे में {rain} मिमी बारिश की संभावना। जल निकासी साफ रखें और बुवाई या छिड़काव रोकें।",
        "te": "24 గంటల్లో {rain} మి.మీ. వర్షం అంచనా. నీటి కాలువలు శుభ్రం చేయండి.",
        "ta": "24 மணி நேரத்தில் {rain} மிமீ மழை எதிர்பார்ப்பு. வடிகால்களை சுத்தம் செய்யவும்.",
    },
    "frost_title": {
        "en": "Cold / frost alert",
        "kn": "ಚಳಿ / ಹಿಮ ಎಚ್ಚರಿಕೆ",
        "hi": "ठंड / पाला चेतावनी",
        "te": "చలి / మంచు హెచ్చరిక",
        "ta": "குளிர் / உறைபனி எச்சரிக்கை",
    },
    "frost_reason": {
        "en": "Minimum temperature may drop to {tmin}°C. Monitor sensitive young plants.",
        "kn": "ಕನಿಷ್ಠ ಉಷ್ಣಾಂಶ {tmin}°C ಗೆ ಇಳಿಯಬಹುದು. ಎಳೆಯ ಬೆಳೆಗಳನ್ನು ಗಮನಿಸಿ.",
        "hi": "न्यूनतम तापमान {tmin}°C तक गिर सकता है। कोमल पौधों पर नज़र रखें।",
        "te": "కనిష్ట ఉష్ణోగ్రత {tmin}°C కు పడిపోవచ్చు. చిన్న మొక్కలను గమనించండి.",
        "ta": "குறைந்தபட்ச வெப்பநிலை {tmin}°C வரை குறையலாம். இளம் பயிர்களை கவனிக்கவும்.",
    },
    "heat_title": {
        "en": "Heat stress alert",
        "kn": "ಬಿಸಿಲಿನ ಒತ್ತಡ ಎಚ್ಚರಿಕೆ",
        "hi": "तेज़ गर्मी की चेतावनी",
        "te": "వేడి ఒత్తిడి హెచ్చరిక",
        "ta": "வெப்ப அழுத்த எச்சரிக்கை",
    },
    "heat_reason": {
        "en": "High temperature up to {tmax}°C forecast. Avoid midday field work and watch soil moisture.",
        "kn": "{tmax}°C ವರೆಗೆ ಬಿಸಿಲು ನಿರೀಕ್ಷೆ. ಮಧ್ಯಾಹ್ನದ ಕೆಲಸ ತಪ್ಪಿಸಿ ಮತ್ತು ತೇವಾಂಶ ಗಮನಿಸಿ.",
        "hi": "{tmax}°C तक तापमान संभव। दोपहर के खेत कार्य से बचें और नमी देखें।",
        "te": "{tmax}°C వరకు వేడి అంచనా. మధ్యాహ్నం పొలం పనులు తగ్గించండి.",
        "ta": "{tmax}°C வரை வெப்பம் இருக்கும். மதிய வயல் வேலைகளை தவிர்க்கவும்.",
    },
    "wind_title": {
        "en": "Strong wind alert",
        "kn": "ಬಲವಾದ ಗಾಳಿ ಎಚ್ಚರಿಕೆ",
        "hi": "तेज़ हवा की चेतावनी",
        "te": "బలమైన గాలి హెచ్చరిక",
        "ta": "பலத்த காற்று எச்சரிக்கை",
    },
    "wind_reason": {
        "en": "Winds up to {wind} km/h forecast. Avoid spraying and secure loose covers.",
        "kn": "{wind} ಕಿ.ಮೀ./ಗಂ. ಗಾಳಿ ನಿರೀಕ್ಷೆ. ಸಿಂಪಡಣೆ ತಪ್ಪಿಸಿ.",
        "hi": "{wind} किमी/घंटा हवा संभव। छिड़काव टालें और खुले सामान सुरक्षित रखें।",
        "te": "{wind} కి.మీ./గం. గాలి అంచనా. పిచికారీ వాయిదా వేయండి.",
        "ta": "{wind} கிமீ/மணி காற்று எதிர்பார்ப்பு. தெளிப்பதை தவிர்க்கவும்.",
    },
    "harvest_good_title": {
        "en": "Good harvest window",
        "kn": "ಕೊಯ್ಲಿಗೆ ಉತ್ತಮ ಸಮಯ",
        "hi": "कटाई के लिए अच्छा समय",
        "te": "కోతకు మంచి సమయం",
        "ta": "அறுவடைக்கு நல்ல நேரம்",
    },
    "harvest_good_reason": {
        "en": "Dry weather ({rain} mm rain) and mild wind ({wind} km/h) support harvesting.",
        "kn": "ಒಣ ಹವಾಮಾನ ({rain} ಮಿ.ಮೀ. ಮಳೆ) ಮತ್ತು ಸಾಧಾರಣ ಗಾಳಿ ({wind} ಕಿ.ಮೀ./ಗಂ.) ಕೊಯ್ಲಿಗೆ ಅನುಕೂಲಕರ.",
        "hi": "सूखा मौसम ({rain} मिमी बारिश) और हल्की हवा ({wind} किमी/घंटा) कटाई के अनुकूल हैं।",
        "te": "పొడి వాతావరణం ({rain} మి.మీ.) మరియు తక్కువ గాలి ({wind} కి.మీ./గం.) కోతకు అనుకూలం.",
        "ta": "வறண்ட வானிலை ({rain} மிமீ மழை) மற்றும் மிதமான காற்று ({wind} கிமீ/மணி) அறுவடைக்கு உகந்தது.",
    },
    "harvest_wait_title": {
        "en": "Hold harvest for rain",
        "kn": "ಮಳೆಗಾಗಿ ಕೊಯ್ಲು ನಿಲ್ಲಿಸಿ",
        "hi": "बारिश के कारण कटाई रोकें",
        "te": "వర్షం కారణంగా కోత ఆపండి",
        "ta": "மழை காரணமாக அறுவடையை ஒத்திவைக்கவும்",
    },
    "harvest_wait_reason": {
        "en": "{rain} mm rain expected. Wait for drier weather before harvesting.",
        "kn": "{rain} ಮಿ.ಮೀ. ಮಳೆ ನಿರೀಕ್ಷೆ. ಒಣ ಹವಾಮಾನಕ್ಕೆ ಕಾಯಿರಿ.",
        "hi": "{rain} मिमी बारिश की संभावना। कटाई से पहले सूखे मौसम की प्रतीक्षा करें।",
        "te": "{rain} మి.మీ. వర్షం అంచనా. కోతకు పొడి రోజు కోసం వేచి ఉండండి.",
        "ta": "{rain} மிமீ மழை எதிர்பார்ப்பு. உலர்ந்த வானிலைக்காக காத்திருக்கவும்.",
    },
    "skip_irrigation_title": {
        "en": "Skip irrigation today",
        "kn": "ಇಂದು ನೀರಾವರಿ ಬಿಟ್ಟುಬಿಡಿ",
        "hi": "आज सिंचाई न करें",
        "te": "ఈరోజు నీటిపారుదల ఆపండి",
        "ta": "இன்று நீர்ப்பாசனத்தை தவிர்க்கவும்",
    },
    "skip_irrigation_reason": {
        "en": "Rain ({rain} mm) or moist topsoil ({sm} m3/m3) is already expected.",
        "kn": "ಮಳೆ ({rain} ಮಿ.ಮೀ.) ಅಥವಾ ಮೇಲ್ಮಣ್ಣಿನ ತೇವಾಂಶ ({sm} m3/m3) ಸಾಕಷ್ಟಿದೆ.",
        "hi": "बारिश ({rain} मिमी) या पर्याप्त मिट्टी नमी ({sm} m3/m3) उपलब्ध है।",
        "te": "వర్షం ({rain} మి.మీ.) లేదా తేమ ({sm} m3/m3) ఇప్పటికే ఉంది.",
        "ta": "மழை ({rain} மிமீ) அல்லது போதுமான ஈரப்பதம் ({sm} m3/m3) உள்ளது.",
    },
    "irrigate_title": {
        "en": "Good day to irrigate",
        "kn": "ನೀರಾವರಿಗೆ ಉತ್ತಮ ದಿನ",
        "hi": "सिंचाई के लिए उपयुक्त दिन",
        "te": "నీటిపారుదలకు మంచి రోజు",
        "ta": "நீர்ப்பாசனம் செய்ய நல்ல நாள்",
    },
    "irrigate_reason": {
        "en": "Low topsoil moisture ({sm} m3/m3) and water demand (ET0 {et0} mm) with little rain.",
        "kn": "ಕಡಿಮೆ ತೇವಾಂಶ ({sm} m3/m3) ಮತ್ತು ಹೆಚ್ಚು ನೀರಿನ ಬೇಡಿಕೆ (ET0 {et0} ಮಿ.ಮೀ.).",
        "hi": "कम मिट्टी नमी ({sm} m3/m3) और अधिक मांग (ET0 {et0} मिमी) के साथ कम बारिश।",
        "te": "తక్కువ తేమ ({sm} m3/m3) మరియు అధిక నీటి అవసరం (ET0 {et0} మి.మీ.).",
        "ta": "குறைந்த ஈரப்பதம் ({sm} m3/m3) மற்றும் அதிக நீர் தேவை (ET0 {et0} மிமீ).",
    },
    "spray_ok_title": {
        "en": "Weather window for spraying",
        "kn": "ಸಿಂಪಡಣೆಗೆ ಅನುಕೂಲ ಹವಾಮಾನ",
        "hi": "छिड़काव के लिए मौसम अनुकूल",
        "te": "పిచికారీకి అనుకూల వాతావరణం",
        "ta": "தெளிப்பதற்கு உகந்த வானிலை",
    },
    "spray_ok_reason": {
        "en": "Weather only: low rain ({rain} mm) and calm wind ({wind} km/h). Follow local expert advice.",
        "kn": "ಹವಾಮಾನ ಮಾತ್ರ: ಕಡಿಮೆ ಮಳೆ ({rain} ಮಿ.ಮೀ.) ಮತ್ತು ಶಾಂತ ಗಾಳಿ ({wind} ಕಿ.ಮೀ./ಗಂ.).",
        "hi": "केवल मौसम स्थिति: कम बारिश ({rain} मिमी) और शांत हवा ({wind} किमी/घंटा)।",
        "te": "వాతావరణ పరిస్థితి మాత్రమే: తక్కువ వర్షం ({rain} మి.మీ.), తక్కువ గాలి ({wind} కి.మీ./గం.).",
        "ta": "வானிலை நிலை மட்டும்: குறைந்த மழை ({rain} மிமீ), அமைதியான காற்று ({wind} கிமீ/மணி).",
    },
    "spray_hold_title": {
        "en": "Hold spraying (weather)",
        "kn": "ಸಿಂಪಡಣೆ ನಿಲ್ಲಿಸಿ (ಹವಾಮಾನ)",
        "hi": "मौसम के कारण छिड़काव रोकें",
        "te": "వాతావరణం వల్ల పిచికారీ ఆపండి",
        "ta": "வானிலை காரணமாக தெளிப்பதை நிறுத்தவும்",
    },
    "spray_hold_reason": {
        "en": "Weather only: rain ({rain} mm) or wind ({wind} km/h) makes conditions unsuitable.",
        "kn": "ಹವಾಮಾನ ಮಾತ್ರ: ಮಳೆ ({rain} ಮಿ.ಮೀ.) ಅಥವಾ ಗಾಳಿ ({wind} ಕಿ.ಮೀ./ಗಂ.) ಅನುಕೂಲಕರವಲ್ಲ.",
        "hi": "केवल मौसम स्थिति: बारिश ({rain} मिमी) या हवा ({wind} किमी/घंटा) अनुकूल नहीं है।",
        "te": "వాతావరణం మాత్రమే: వర్షం ({rain} మి.మీ.) లేదా గాలి ({wind} కి.మీ./గం.) అనుకూలం కాదు.",
        "ta": "வானிலை நிலை மட்டும்: மழை ({rain} மிமீ) அல்லது காற்று ({wind} கிமீ/மணி) உகந்தது அல்ல.",
    },
    "field_work_title": {
        "en": "Clear field-work window",
        "kn": "ಹೊಲದ ಕೆಲಸಕ್ಕೆ ಉತ್ತಮ ಸಮಯ",
        "hi": "खेत के काम के लिए अच्छा समय",
        "te": "పొలం పనులకు మంచి సమయం",
        "ta": "வயல் வேலைக்கு உகந்த நேரம்",
    },
    "field_work_reason": {
        "en": "Light rain ({rain} mm) and manageable wind ({wind} km/h) expected today.",
        "kn": "ಇಂದು ಕಡಿಮೆ ಮಳೆ ({rain} ಮಿ.ಮೀ.) ಮತ್ತು ಸಾಧಾರಣ ಗಾಳಿ ({wind} ಕಿ.ಮೀ./ಗಂ.) ನಿರೀಕ್ಷೆ.",
        "hi": "आज हल्की बारिश ({rain} मिमी) और सामान्य हवा ({wind} किमी/घंटा) की उम्मीद है।",
        "te": "ఈరోజు తక్కువ వర్షం ({rain} మి.మీ.) మరియు సాధారణ గాలి ({wind} కి.మీ./గం.) ఉంది.",
        "ta": "இன்று குறைந்த மழை ({rain} மிமீ) மற்றும் மிதமான காற்று ({wind} கிமீ/மணி) இருக்கும்.",
    },
}


def _msg(key: str, lang: LangCode, **kwargs: Any) -> str:
    row = TODAY_COPY.get(key) or {}
    tpl = row.get(lang) or row.get("en") or key
    try:
        return tpl.format(**kwargs)
    except (KeyError, ValueError):
        return tpl


@lru_cache(maxsize=1)
def _load_crop_stages_map() -> dict[str, tuple[list[FieldGrowthStageSpan], str]]:
    if not CROPS_PATH.is_file():
        return {}
    raw = json.loads(CROPS_PATH.read_text(encoding="utf-8"))
    out: dict[str, tuple[list[FieldGrowthStageSpan], str]] = {}
    for crop in raw.get("crops", []):
        cid = str(crop.get("id", "")).lower()
        gs = crop.get("growth_stages") or {}
        spans = [
            FieldGrowthStageSpan(
                id=str(s["id"]),  # type: ignore[arg-type]
                start_day=int(s["start_day"]),
                end_day=int(s["end_day"]),
            )
            for s in (gs.get("stages") or [])
        ]
        ver = str(gs.get("verification") or "TODO-VERIFY")
        if cid and spans:
            out[cid] = (spans, ver)
    return out


def compute_crop_stage(
    crop_id: str,
    sowing_date: str | None,
    stage_override: GrowthStageName | None,
    *,
    today_date: date | None = None,
) -> tuple[
    int | None,
    GrowthStageName | None,
    str,
    list[FieldGrowthStageSpan],
    str,
    bool,
]:
    """Return (days_since_sowing, stage, stage_source, spans, verification, harvest_checkin_due)."""
    stages_map = _load_crop_stages_map()
    spans, ver = stages_map.get(crop_id.strip().lower(), ([], "TODO-VERIFY"))
    ref_today = today_date or datetime.now(UTC).date()

    days: int | None = None
    if sowing_date:
        try:
            sd = date.fromisoformat(sowing_date)
            days = max(1, (ref_today - sd).days + 1)
        except ValueError:
            days = None

    harvest_due = False
    max_day = max((s.end_day for s in spans), default=0)
    if days is not None and max_day > 0 and days >= max_day:
        harvest_due = True

    if stage_override is not None:
        return days, stage_override, "farmer_override", spans, ver, harvest_due

    if days is None or not spans:
        return days, None, "missing_sowing_date", spans, ver, harvest_due

    for sp in spans:
        if sp.start_day <= days <= sp.end_day:
            return days, sp.id, "computed_from_sowing_date", spans, ver, harvest_due

    if days > max_day:
        return days, "maturity", "computed_from_sowing_date", spans, ver, True
    return days, spans[0].id, "computed_from_sowing_date", spans, ver, harvest_due


def evaluate_today_actions(
    *,
    stage: GrowthStageName | None,
    today_day: DailyWeatherSummary,
    settings: Settings,
    lang: LangCode,
    fetched_at: str,
    cached: bool,
    cache_age_seconds: float,
    action_states: list[FieldActionStateOut] | None = None,
    now_dt: datetime | None = None,
) -> list[FieldTodayAction]:
    """Evaluate strictly deterministic weather + stage rules; return at most 3 prioritised actions."""
    rain = float(today_day.precipitation_sum_mm or 0.0)
    tmax = float(today_day.temp_max_c) if today_day.temp_max_c is not None else None
    tmin = float(today_day.temp_min_c) if today_day.temp_min_c is not None else None
    wind = float(today_day.wind_speed_max_kmh or 0.0)
    sm = today_day.soil_moisture_mean
    et0 = today_day.et0_sum_mm

    src = "Open-Meteo 7-day forecast"
    tsrc = settings.DAY_THRESHOLDS_SOURCE
    candidates: list[FieldTodayAction] = []

    def _add(
        key: str,
        category: str,
        priority: int,
        severity: str,
        title_key: str,
        reason_key: str,
        dp: dict[str, float | int | str | None],
        fmt: dict[str, Any],
    ) -> None:
        candidates.append(
            FieldTodayAction(
                key=key,
                category=category,  # type: ignore[arg-type]
                priority=priority,
                severity=severity,  # type: ignore[arg-type]
                title=_msg(title_key, lang),
                reason=_msg(reason_key, lang, **fmt),
                data_points=dp,
                source=src,
                fetched_at=fetched_at,
                cached=cached,
                cache_age_seconds=round(cache_age_seconds, 1),
                verification="TODO-VERIFY",
                threshold_source=tsrc,
            )
        )

    # 1. Alerts (highest priority)
    if rain >= settings.DAY_HEAVY_RAIN_24H_MM:
        _add(
            "heavy_rain_alert",
            "alert",
            10,
            "alert",
            "heavy_rain_title",
            "heavy_rain_reason",
            {"rain_mm": round(rain, 1), "threshold_mm": settings.DAY_HEAVY_RAIN_24H_MM},
            {"rain": round(rain, 1)},
        )
    if tmin is not None and tmin <= settings.DAY_FROST_ALERT_C:
        _add(
            "frost_alert",
            "alert",
            15,
            "alert",
            "frost_title",
            "frost_reason",
            {"temp_min_c": round(tmin, 1), "threshold_c": settings.DAY_FROST_ALERT_C},
            {"tmin": round(tmin, 1)},
        )
    if tmax is not None and tmax >= settings.DAY_HEAT_ALERT_C:
        _add(
            "heat_alert",
            "alert",
            20,
            "alert",
            "heat_title",
            "heat_reason",
            {"temp_max_c": round(tmax, 1), "threshold_c": settings.DAY_HEAT_ALERT_C},
            {"tmax": round(tmax, 1)},
        )
    if wind >= settings.DAY_STRONG_WIND_ALERT_KMH:
        _add(
            "wind_alert",
            "alert",
            25,
            "alert",
            "wind_title",
            "wind_reason",
            {"wind_max_kmh": round(wind, 1), "threshold_kmh": settings.DAY_STRONG_WIND_ALERT_KMH},
            {"wind": round(wind, 1)},
        )

    # 2. Stage-aware harvest window (during maturity)
    if stage == "maturity":
        if rain >= settings.DAY_HARVEST_RAIN_WAIT_MM:
            _add(
                "harvest_wait",
                "harvest",
                30,
                "action",
                "harvest_wait_title",
                "harvest_wait_reason",
                {"rain_mm": round(rain, 1)},
                {"rain": round(rain, 1)},
            )
        else:
            _add(
                "harvest_good",
                "harvest",
                35,
                "action",
                "harvest_good_title",
                "harvest_good_reason",
                {"rain_mm": round(rain, 1), "wind_max_kmh": round(wind, 1)},
                {"rain": round(rain, 1), "wind": round(wind, 1)},
            )

    # 3. Irrigation decision (skip on rain/wet topsoil vs irrigate on dry/high ET0)
    if rain >= 10.0 or (sm is not None and sm >= settings.DAY_WET_SOIL_MOISTURE):
        _add(
            "skip_irrigation",
            "irrigation",
            40,
            "action",
            "skip_irrigation_title",
            "skip_irrigation_reason",
            {"rain_mm": round(rain, 1), "soil_moisture_0_1": round(sm, 3) if sm is not None else None},
            {"rain": round(rain, 1), "sm": f"{sm:.2f}" if sm is not None else "--"},
        )
    elif (
        sm is not None
        and sm <= settings.DAY_DRY_SOIL_MOISTURE
        and et0 is not None
        and et0 >= settings.DAY_IRRIGATION_ET0_MM
    ):
        _add(
            "irrigate",
            "irrigation",
            42,
            "action",
            "irrigate_title",
            "irrigate_reason",
            {"soil_moisture_0_1": round(sm, 3), "et0_mm": round(et0, 2), "rain_mm": round(rain, 1)},
            {"sm": f"{sm:.2f}", "et0": round(et0, 1)},
        )

    # 4. Spraying window (weather conditions ONLY — zero chemicals, zero doses)
    if rain < settings.DAY_SPRAY_RAIN_WAIT_MM and wind < settings.DAY_SPRAY_WIND_WAIT_KMH:
        _add(
            "spray_window_ok",
            "spraying",
            55,
            "info",
            "spray_ok_title",
            "spray_ok_reason",
            {"rain_mm": round(rain, 1), "wind_max_kmh": round(wind, 1)},
            {"rain": round(rain, 1), "wind": round(wind, 1)},
        )
    else:
        _add(
            "spray_hold",
            "spraying",
            58,
            "info",
            "spray_hold_title",
            "spray_hold_reason",
            {"rain_mm": round(rain, 1), "wind_max_kmh": round(wind, 1)},
            {"rain": round(rain, 1), "wind": round(wind, 1)},
        )

    # 5. Field-work window
    if rain < settings.DAY_FIELD_WORK_RAIN_MAX_MM and wind < settings.DAY_STRONG_WIND_ALERT_KMH:
        _add(
            "field_work_window",
            "field_work",
            65,
            "info",
            "field_work_title",
            "field_work_reason",
            {"rain_mm": round(rain, 1), "wind_max_kmh": round(wind, 1)},
            {"rain": round(rain, 1), "wind": round(wind, 1)},
        )

    # Filter Done / Dismissed / actively Snoozed actions
    ref_now = now_dt or datetime.now(UTC)
    hidden: set[str] = set()
    for st in action_states or []:
        if st.status in {"done", "dismissed"}:
            hidden.add(st.action_key)
        elif st.status == "snoozed" and st.snooze_until:
            try:
                until = datetime.fromisoformat(st.snooze_until.replace("Z", "+00:00"))
                if until.tzinfo is None:
                    until = until.replace(tzinfo=UTC)
                if until > ref_now:
                    hidden.add(st.action_key)
            except ValueError:
                pass

    visible = [a for a in candidates if a.key not in hidden]
    visible.sort(key=lambda a: a.priority)
    return visible[:3]


async def build_field_today(
    *,
    field: SavedFieldOut,
    lang: LangCode,
    registry: ProviderRegistry,
    settings: Settings,
    storage: Any,
    cache: Any = None,
    today_date: date | None = None,
) -> FieldTodayResponse:
    days, stage, stage_source, spans, ver, harvest_due = compute_crop_stage(
        field.crop_id,
        field.sowing_date,
        field.stage_override,
        today_date=today_date,
    )
    action_states = storage.list_action_states(field.id)
    past_seasons = storage.list_field_history(field.id)

    weather: WeatherResponse | None = None
    try:
        weather = await get_weather(
            field.lat_round,
            field.lon_round,
            registry=registry,
            settings=settings,
            cache=cache,
        )
    except HTTPException:
        weather = None

    if weather is None or weather.status != "ok" or not weather.daily:
        return FieldTodayResponse(
            field_id=field.id,
            field_label=field.field_label,
            crop_id=field.crop_id,
            season=field.season,
            lang=lang,
            sowing_date=field.sowing_date,
            days_since_sowing=days,
            stage=stage,
            stage_source=stage_source,  # type: ignore[arg-type]
            stage_override=field.stage_override,
            stages=spans,
            stage_verification=ver,
            harvest_checkin_due=harvest_due,
            forecast_status="unavailable",
            forecast_fetched_at=weather.fetched_at if weather else "",
            forecast_cached=weather.cached if weather else False,
            forecast_cache_age_seconds=weather.cache_age_seconds if weather else 0.0,
            actions=[],
            past_seasons=past_seasons,
            push_digest_enabled=settings.push_effectively_enabled,
        )

    actions = evaluate_today_actions(
        stage=stage,
        today_day=weather.daily[0],
        settings=settings,
        lang=lang,
        fetched_at=weather.fetched_at,
        cached=weather.cached,
        cache_age_seconds=weather.cache_age_seconds,
        action_states=action_states,
    )
    return FieldTodayResponse(
        field_id=field.id,
        field_label=field.field_label,
        crop_id=field.crop_id,
        season=field.season,
        lang=lang,
        sowing_date=field.sowing_date,
        days_since_sowing=days,
        stage=stage,
        stage_source=stage_source,  # type: ignore[arg-type]
        stage_override=field.stage_override,
        stages=spans,
        stage_verification=ver,
        harvest_checkin_due=harvest_due,
        forecast_status="ok",
        forecast_fetched_at=weather.fetched_at,
        forecast_cached=weather.cached,
        forecast_cache_age_seconds=weather.cache_age_seconds,
        actions=actions,
        past_seasons=past_seasons,
        push_digest_enabled=settings.push_effectively_enabled,
    )
