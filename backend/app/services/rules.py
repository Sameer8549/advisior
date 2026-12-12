"""Deterministic crop suitability rule engine with template explanations."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import DATA_DIR, Settings, get_settings
from app.schemas import (
    CropFact,
    CropFactorBreakdown,
    CropResult,
    CropScoreBreakdown,
    ExcludedCrop,
    RainLevel,
    RecommendRequest,
    RecommendResponse,
    Season,
    SoilType,
    SourceInfo,
    WaterSource,
)
from app.services.ml_model import ModelStatus, compute_ml_adjustments, load_ml_model

CROPS_JSON_PATH = DATA_DIR / "crops.json"
CROPS_USER_CSV_PATH = DATA_DIR / "crops_user.csv"
REASONS_JSON_PATH = DATA_DIR / "reasons.json"

MONTH_NAMES = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


@dataclass
class RuleAssets:
    rules_version: str
    source_note: str
    source_file: str
    crops: list[dict[str, Any]]
    reasons: dict[str, Any]


def _split_tokens(raw: str) -> list[str]:
    return [tok.strip().lower() for tok in raw.replace(";", "|").split("|") if tok.strip()]


def load_crops_from_user_csv(csv_path: Path) -> dict[str, Any]:
    """Convert backend/app/data/crops_user.csv into crops.json structure if present."""
    crops: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            crop_id = (row.get("id") or row.get("crop") or "").strip().lower()
            if not crop_id:
                continue
            src = (row.get("source") or "crops_user.csv").strip()
            ver = (row.get("verification") or "VERIFIED").strip()
            sowing_start = int(row.get("sowing_start", 5))
            sowing_end = int(row.get("sowing_end", 6))
            sowing_label = (
                row.get("sowing_label") or f"{MONTH_NAMES[sowing_start]} - {MONTH_NAMES[sowing_end]}"
            )
            seasons_best = _split_tokens(row.get("season_best", "kharif"))
            sowing_map = {
                s: {
                    "range": [sowing_start, sowing_end],
                    "label": sowing_label,
                    "verification": ver,
                    "source": src,
                }
                for s in (seasons_best + _split_tokens(row.get("season_ok", "")))
            }
            crops.append(
                {
                    "id": crop_id,
                    "name": (row.get("name") or crop_id.title()).strip(),
                    "names": {
                        "en": (row.get("name_en") or row.get("name") or crop_id.title()).strip(),
                        "kn": (row.get("name_kn") or crop_id.title()).strip(),
                        "hi": (row.get("name_hi") or crop_id.title()).strip(),
                    },
                    "tone": (row.get("tone") or f"crop-{crop_id}").strip(),
                    "verification": ver,
                    "source": src,
                    "soil": {
                        "best": _split_tokens(row.get("soil_best", "")),
                        "ok": _split_tokens(row.get("soil_ok", "")),
                        "verification": ver,
                        "source": src,
                    },
                    "season": {
                        "best": seasons_best,
                        "ok": _split_tokens(row.get("season_ok", "")),
                        "verification": ver,
                        "source": src,
                    },
                    "rain": {
                        "best": _split_tokens(row.get("rain_best", "")),
                        "ok": _split_tokens(row.get("rain_ok", "")),
                        "verification": ver,
                        "source": src,
                    },
                    "water": {
                        "best": _split_tokens(row.get("water_best", "")),
                        "ok": _split_tokens(row.get("water_ok", "")),
                        "verification": ver,
                        "source": src,
                    },
                    "sowing_months": sowing_map,
                    "duration_days": {
                        "min": int(row.get("duration_min", 100)),
                        "max": int(row.get("duration_max", 130)),
                        "display": (row.get("duration_display") or "100-130 d").strip(),
                        "harvest": (row.get("duration_harvest") or "100-130 days").strip(),
                        "verification": ver,
                        "source": src,
                    },
                    "water_need": (row.get("water_need") or "Medium").strip(),
                    "risk": (row.get("risk") or "Medium").strip(),
                    "cautions": {
                        "en": (row.get("caution_en") or "Check local field drainage.").strip(),
                        "kn": (row.get("caution_kn") or "Check local field drainage.").strip(),
                        "hi": (row.get("caution_hi") or "Check local field drainage.").strip(),
                        "verification": ver,
                        "source": src,
                    },
                }
            )
    return {
        "rules_version": "user-csv",
        "source_note": "Loaded from backend/app/data/crops_user.csv",
        "crops": crops,
    }


def load_rule_assets(
    crops_path: Path = CROPS_JSON_PATH,
    user_csv_path: Path = CROPS_USER_CSV_PATH,
    reasons_path: Path = REASONS_JSON_PATH,
) -> RuleAssets:
    """Load crops rule table (preferring crops_user.csv if present) and reasons templates."""
    reasons = json.loads(reasons_path.read_text(encoding="utf-8"))
    if user_csv_path.is_file():
        data = load_crops_from_user_csv(user_csv_path)
        source_file = str(user_csv_path.name)
    else:
        data = json.loads(crops_path.read_text(encoding="utf-8"))
        source_file = str(crops_path.name)

    return RuleAssets(
        rules_version=str(data.get("rules_version", "unknown")),
        source_note=str(data.get("source_note", "")),
        source_file=source_file,
        crops=list(data.get("crops", [])),
        reasons=reasons,
    )


def score_factor(value: str, spec: dict[str, Any]) -> tuple[float, str]:
    """Score a single condition: 1.0 for best, 0.5 for ok, 0.0 otherwise."""
    if value in spec.get("best", []):
        return 1.0, "best"
    if value in spec.get("ok", []):
        return 0.5, "ok"
    return 0.0, "mismatch"


def map_fit_score(numeric_score: float) -> int:
    """Map 0-100 suitability score onto discrete fit 1-5."""
    if numeric_score >= 90.0:
        return 5
    if numeric_score >= 75.0:
        return 4
    if numeric_score >= 60.0:
        return 3
    if numeric_score >= 40.0:
        return 2
    return 1


def compute_rule_score(
    crop: dict[str, Any],
    soil: str,
    season: str,
    rain: str,
    water: str,
    settings: Settings,
) -> tuple[float, dict[str, tuple[float, str]]]:
    """Compute weighted 0-100 rule score and per-factor ratings."""
    factors = {
        "soil": score_factor(soil, crop["soil"]),
        "season": score_factor(season, crop["season"]),
        "rain": score_factor(rain, crop["rain"]),
        "water": score_factor(water, crop["water"]),
    }
    raw = 100.0 * (
        settings.RULE_WEIGHT_SOIL * factors["soil"][0]
        + settings.RULE_WEIGHT_SEASON * factors["season"][0]
        + settings.RULE_WEIGHT_RAIN * factors["rain"][0]
        + settings.RULE_WEIGHT_WATER * factors["water"][0]
    )
    return round(raw, 2), factors


def _locale_reasons(reasons: dict[str, Any], locale: str) -> dict[str, Any]:
    loc_map = reasons.get("locales")
    if isinstance(loc_map, dict) and isinstance(loc_map.get(locale), dict):
        return loc_map[locale]
    return reasons


def _blocking_reason(
    crop: dict[str, Any],
    factors: dict[str, tuple[float, str]],
    req: RecommendRequest,
    reasons: dict[str, Any],
    *,
    is_season_mismatch: bool,
) -> tuple[str, str]:
    loc_reasons = _locale_reasons(reasons, req.locale)
    labels = loc_reasons["labels"]
    rain_desc = loc_reasons["rain_descriptions"][req.rain.value]
    crop_display = crop["names"].get(req.locale) if req.locale != "en" else crop["name"]
    crop_display = crop_display or crop["name"]
    if is_season_mismatch:
        best_seasons = ", ".join(labels["season"][s] for s in crop["season"].get("best", [])) or "another"
        msg = loc_reasons["excluded"]["season_mismatch"].format(
            crop=crop_display,
            best_seasons=best_seasons,
            season_label=labels["season"][req.season.value],
        )
        return "season_mismatch", msg

    weakest_key = min(("soil", "rain", "water"), key=lambda k: factors[k][0])
    if factors[weakest_key][0] == 0.0:
        code = f"{weakest_key}_mismatch"
        msg = loc_reasons["excluded"][code].format(
            crop=crop_display,
            soil_label=labels["soil"][req.soil.value],
            rain_label=labels["rain"][req.rain.value],
            rain_desc=rain_desc,
            water_label=labels["water"][req.water.value],
        )
        return code, msg

    return "lower_rank", loc_reasons["excluded"]["lower_rank"].format(crop=crop_display)


def _build_why_points(
    crop: dict[str, Any],
    factors: dict[str, tuple[float, str]],
    req: RecommendRequest,
    reasons: dict[str, Any],
    ml_delta: float,
) -> list[str]:
    loc_reasons = _locale_reasons(reasons, req.locale)
    labels = loc_reasons["labels"]
    rain_desc = loc_reasons["rain_descriptions"][req.rain.value]
    soil_label = labels["soil"][req.soil.value]
    water_label = labels["water"][req.water.value]
    crop_display = (crop["names"].get(req.locale) if req.locale != "en" else crop["name"]) or crop["name"]
    ctx = {
        "crop": crop_display,
        "soil_cap": soil_label[0].upper() + soil_label[1:],
        "season_label": labels["season"][req.season.value],
        "rain_label": labels["rain"][req.rain.value],
        "rain_desc": rain_desc,
        "water_cap": water_label[0].upper() + water_label[1:],
    }
    points: list[str] = []
    for key in ("soil", "season", "rain", "water"):
        tier = factors[key][1]
        if tier in ("best", "ok"):
            points.append(loc_reasons["why_factors"][key][tier].format(**ctx))

    if ml_delta >= 1.0:
        points.append(loc_reasons["why_factors"]["ml_positive"].format(crop=crop_display, delta=ml_delta))
    elif ml_delta <= -1.0:
        points.append(loc_reasons["why_factors"]["ml_negative"].format(crop=crop_display, delta=ml_delta))

    return points or [loc_reasons["why_factors"]["season"]["ok"].format(**ctx)]


def _evaluate_candidates(
    assets: RuleAssets,
    soil: str,
    season: str,
    rain: str,
    water: str,
    settings: Settings,
    ml_adjustments: dict[str, float],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    eligible: list[dict[str, Any]] = []
    season_excluded: list[dict[str, Any]] = []

    for crop in assets.crops:
        rule_score, factors = compute_rule_score(crop, soil, season, rain, water, settings)
        if factors["season"][0] == 0.0:
            season_excluded.append({"crop": crop, "factors": factors})
            continue
        ml_delta = ml_adjustments.get(crop["id"], 0.0)
        final_score = max(0.0, min(100.0, round(rule_score + ml_delta, 2)))
        eligible.append(
            {
                "crop": crop,
                "rule_score": rule_score,
                "ml_delta": ml_delta,
                "final_score": final_score,
                "fit_score": map_fit_score(final_score),
                "factors": factors,
            }
        )

    eligible.sort(key=lambda item: (-item["final_score"], -item["rule_score"], item["crop"]["id"]))
    return eligible, season_excluded


def _build_improve_hints(
    assets: RuleAssets,
    req: RecommendRequest,
    settings: Settings,
    ml_adjustments: dict[str, float],
    base_strong_count: int,
) -> list[str]:
    reasons = _locale_reasons(assets.reasons, req.locale)
    labels = reasons["labels"]
    hints: list[str] = []

    for candidate_water in (WaterSource.BOREWELL, WaterSource.DRIP, WaterSource.CANAL):
        if candidate_water == req.water:
            continue
        alt_eligible, _ = _evaluate_candidates(
            assets,
            req.soil.value,
            req.season.value,
            req.rain.value,
            candidate_water.value,
            settings,
            ml_adjustments,
        )
        alt_strong = [item for item in alt_eligible[:3] if item["fit_score"] >= 3]
        extra = len(alt_strong) - base_strong_count
        if extra > 0:
            crop_word = "crop" if extra == 1 else "crops"
            hints.append(
                reasons["improve"]["water_upgrade"].format(
                    water_label=labels["water"][candidate_water.value],
                    extra=extra,
                    crop_word=crop_word,
                    best_crop=alt_strong[0]["crop"]["name"],
                )
            )
            break

    for candidate_season in (Season.KHARIF, Season.RABI, Season.ZAID):
        if candidate_season == req.season:
            continue
        alt_eligible, _ = _evaluate_candidates(
            assets,
            req.soil.value,
            candidate_season.value,
            req.rain.value,
            req.water.value,
            settings,
            ml_adjustments,
        )
        alt_strong = [item for item in alt_eligible[:3] if item["fit_score"] >= 3]
        extra = len(alt_strong) - base_strong_count
        if extra > 0:
            crop_word = "crop" if extra == 1 else "crops"
            hints.append(
                reasons["improve"]["season_switch"].format(
                    season_label=labels["season"][candidate_season.value],
                    extra=extra,
                    crop_word=crop_word,
                    best_crop=alt_strong[0]["crop"]["name"],
                )
            )
            break

    if req.soil_card is None:
        hints.append(reasons["improve"]["soil_card_tip"])
    if not hints:
        hints.append(reasons["improve"]["drainage_tip"])
    return hints


def recommend_crops(
    req: RecommendRequest,
    settings: Settings | None = None,
    assets: RuleAssets | None = None,
    model_status: ModelStatus | None = None,
) -> RecommendResponse:
    """Compute deterministic top-3 recommendations, exclusions, and improvement hints."""
    cfg = settings or get_settings()
    loaded_assets = assets or load_rule_assets()
    reasons = loaded_assets.reasons
    loc_reasons = _locale_reasons(reasons, req.locale)
    labels = loc_reasons["labels"]
    facts_labels = loc_reasons.get("facts", {"sow": "Sow", "harvest": "Harvest", "water": "Water"})

    ml_adjustments: dict[str, float] = {}
    ml_used = False
    if req.soil_card is not None:
        status = model_status or load_ml_model()
        ml_adjustments, ml_used = compute_ml_adjustments(
            req.soil_card,
            status,
            max_adjustment=cfg.ML_ADJUSTMENT_MAX,
        )

    eligible, season_excluded = _evaluate_candidates(
        loaded_assets,
        req.soil.value,
        req.season.value,
        req.rain.value,
        req.water.value,
        cfg,
        ml_adjustments,
    )

    top_items = eligible[:3]
    overflow_items = eligible[3:]

    recommendations: list[CropResult] = []
    for item in top_items:
        crop = item["crop"]
        fit_score = item["fit_score"]
        fit_label = loc_reasons["fit_labels"][str(fit_score)]
        sowing_info = crop["sowing_months"].get(req.season.value) or next(
            iter(crop["sowing_months"].values())
        )
        sowing_range = sowing_info["range"]
        sowing_tuple = (int(sowing_range[0]), int(sowing_range[1]))
        crop_display = (crop["names"].get(req.locale) if req.locale != "en" else crop["name"]) or crop["name"]

        summary = loc_reasons["summary"].format(
            crop=crop_display,
            fit_lower=fit_label.lower(),
            soil_label=labels["soil"][req.soil.value],
            season_label=labels["season"][req.season.value],
            rain_label=labels["rain"][req.rain.value],
            water_label=labels["water"][req.water.value],
        )
        weights = (
            ("soil", cfg.RULE_WEIGHT_SOIL),
            ("season", cfg.RULE_WEIGHT_SEASON),
            ("rain", cfg.RULE_WEIGHT_RAIN),
            ("water", cfg.RULE_WEIGHT_WATER),
        )
        factor_breakdown = [
            CropFactorBreakdown(
                factor=fkey,  # type: ignore[arg-type]
                weight_pct=round(w * 100),
                match=item["factors"][fkey][1],  # type: ignore[arg-type]
                score_points=round(100.0 * w * item["factors"][fkey][0], 1),
                max_points=round(100.0 * w, 1),
            )
            for fkey, w in weights
        ]
        score_breakdown = CropScoreBreakdown(
            rule_score=round(float(item["rule_score"]), 1),
            ml_delta=round(float(item["ml_delta"]), 1),
            final_score=round(float(item["final_score"]), 1),
            factors=factor_breakdown,
        )
        recommendations.append(
            CropResult(
                name=crop["name"],
                local={k: crop["names"].get(k, crop["name"]) for k in ("en", "kn", "hi", "te", "ta")},
                tone=crop["tone"],
                score=fit_score,
                fit=fit_label,
                reason=summary,
                facts=[
                    CropFact(icon="calendar", label=facts_labels["sow"], value=sowing_info["label"]),
                    CropFact(
                        icon="clock",
                        label=facts_labels["harvest"],
                        value=crop["duration_days"]["harvest"],
                    ),
                    CropFact(icon="water", label=facts_labels["water"], value=crop["water_need"]),
                ],
                why=_build_why_points(crop, item["factors"], req, reasons, item["ml_delta"]),
                warning=crop["cautions"].get(req.locale, crop["cautions"]["en"]),
                sowing=sowing_tuple,
                water=crop["water_need"],
                duration=crop["duration_days"]["display"],
                risk=crop["risk"],
                breakdown=score_breakdown,
            )
        )

    excluded: list[ExcludedCrop] = []
    for item in season_excluded:
        crop = item["crop"]
        code, msg = _blocking_reason(crop, item["factors"], req, reasons, is_season_mismatch=True)
        excluded.append(ExcludedCrop(crop=crop["id"], name=crop["name"], reason_code=code, reason=msg))

    for item in overflow_items:
        crop = item["crop"]
        code, msg = _blocking_reason(crop, item["factors"], req, reasons, is_season_mismatch=False)
        excluded.append(ExcludedCrop(crop=crop["id"], name=crop["name"], reason_code=code, reason=msg))

    strong_count = sum(1 for item in recommendations if item.score >= 3)
    no_strong_match = strong_count < 2
    improve = _build_improve_hints(loaded_assets, req, cfg, ml_adjustments, strong_count)

    sources = [
        SourceInfo(
            name=f"agronomy_rules:{loaded_assets.source_file}",
            verification="VERIFIED" if loaded_assets.source_file.endswith(".csv") else "TODO-VERIFY",
            source=loaded_assets.source_note,
        )
    ]
    if ml_used:
        sources.append(
            SourceInfo(
                name="ml:Crop_recommendation.csv",
                verification="OFFLINE_DATASET_ONLY",
                source=(
                    "Kaggle Crop_recommendation.csv "
                    "(bounded +/-10 rule-score adjustment on covered crops only)"
                ),
            )
        )

    return RecommendResponse(
        recommendations=recommendations,
        excluded=excluded,
        improve=improve,
        no_strong_match=no_strong_match,
        ml_used=ml_used,
        rules_version=loaded_assets.rules_version,
        sources=sources,
    )


__all__ = [
    "RainLevel",
    "RuleAssets",
    "Season",
    "SoilType",
    "WaterSource",
    "compute_rule_score",
    "load_rule_assets",
    "map_fit_score",
    "recommend_crops",
    "score_factor",
]
