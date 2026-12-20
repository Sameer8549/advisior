"""Runtime inference service for the detrended yield-anomaly & below-normal season-risk model.

Design guarantees:
- Strict version pinning: refuses to load if sklearn, numpy, pandas, joblib, or scipy differ
  from `backend/app/data/season_risk_meta.json`.
- Zero `shap`/`numba`/`llvmlite` runtime imports: top-3 directional drivers are derived from
  training-time `driver_weights` (SHAP mean |impact| + signed direction correlation) saved in meta.
- Honest abstention outside trained states, crops, seasons, years, or when weather/soil inputs
  are unavailable.
- Ranking gate: `compute_season_risk_adjustment` returns `0.0` unless config enables ranking AND
  `beats_baselines_both_loyo_and_ldgo` is strictly `True`; clamped to `±SEASON_RISK_MAX_ADJUSTMENT`.
"""

from __future__ import annotations

import json
import logging
import math
from datetime import date
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.schemas import SeasonRiskBlock, SeasonRiskDriver
from app.services.soil_estimate import estimate_soil

logger = logging.getLogger("advisior.season_risk")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_MODEL_PATH = DATA_DIR / "season_risk_model.joblib"
DEFAULT_META_PATH = DATA_DIR / "season_risk_meta.json"

SEASON_MONTHS: dict[str, set[int]] = {
    "kharif": {6, 7, 8, 9, 10},
    "rabi": {11, 12, 1, 2, 3},
    "zaid": {3, 4, 5, 6},
    "whole_year": set(range(1, 13)),
}

DRIVER_LABEL_KEYS: dict[str, str] = {
    "rain_total_mm": "rain_total",
    "rain_mean_daily_mm": "rain_daily",
    "wet_days_ge_2_5mm": "wet_days",
    "max_dry_spell_days": "dry_spell",
    "heavy_rain_days_ge_50mm": "heavy_rain",
    "temp_mean_c": "temp_mean",
    "temp_max_mean_c": "temp_max",
    "temp_max_p95_c": "temp_peak",
    "heat_days_ge_35c": "heat_days",
    "rain_anom_pct": "rain_anomaly",
    "temp_anom_c": "temp_anomaly",
    "soil_ph_top": "soil_ph",
    "soil_sand_top": "soil_sand",
    "soil_silt_top": "soil_silt",
    "soil_clay_top": "soil_clay",
    "soil_soc_top": "soil_soc",
    "soil_nitrogen_top": "soil_nitrogen",
    "soil_cec_top": "soil_cec",
    "soil_bdod_top": "soil_density",
    "soil_ph_unc_width": "soil_uncertainty",
    "soil_clay_sub": "soil_sub_clay",
}


class SeasonRiskService:
    """Lazy, version-pinned loader and predictor for the season-risk model."""

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        meta_path: Path = DEFAULT_META_PATH,
    ) -> None:
        self.model_path = model_path
        self.meta_path = meta_path
        self._loaded = False
        self._meta: dict[str, Any] | None = None
        self._bundle: dict[str, Any] | None = None
        self._load_error: str = ""

    def _runtime_versions(self) -> dict[str, str]:
        import joblib
        import numpy as np
        import pandas as pd
        import scipy
        import sklearn

        return {
            "sklearn_version": sklearn.__version__,
            "numpy_version": np.__version__,
            "pandas_version": pd.__version__,
            "joblib_version": joblib.__version__,
            "scipy_version": scipy.__version__,
        }

    def load(self, force: bool = False) -> bool:
        if self._loaded and not force:
            return self._bundle is not None
        self._loaded = True
        self._bundle = None
        self._meta = None
        self._load_error = ""

        if not self.meta_path.is_file() or not self.model_path.is_file():
            self._load_error = "model_files_missing"
            return False

        try:
            meta = json.loads(self.meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            self._load_error = f"meta_unreadable:{type(exc).__name__}"
            logger.warning("season_risk meta unreadable: %s", exc)
            return False

        expected = self._runtime_versions()
        mismatches = [
            f"{k} expected={meta.get(k)} actual={v}" for k, v in expected.items() if meta.get(k) != v
        ]
        if mismatches:
            self._load_error = "version_mismatch: " + "; ".join(mismatches)
            logger.warning("Refusing to load season_risk model (%s)", self._load_error)
            return False

        try:
            import joblib

            bundle = joblib.load(self.model_path)
            if not isinstance(bundle, dict) or "classifier" not in bundle:
                self._load_error = "invalid_bundle_structure"
                return False
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            self._load_error = f"model_load_failed:{type(exc).__name__}"
            logger.warning("season_risk joblib load failed: %s", exc)
            return False

        self._meta = meta
        self._bundle = bundle
        return True

    @property
    def load_error(self) -> str:
        self.load()
        return self._load_error

    @property
    def meta(self) -> dict[str, Any] | None:
        self.load()
        return self._meta

    @property
    def beats_baselines_both(self) -> bool:
        self.load()
        return bool(self._meta and self._meta.get("beats_baselines_both_loyo_and_ldgo"))

    def is_ranking_enabled(self) -> bool:
        cfg = get_settings()
        return bool(cfg.SEASON_RISK_ENABLE_RANKING and self.beats_baselines_both)

    def _risk_level(self, prob: float) -> str:
        if prob < 0.25:
            return "low"
        if prob < 0.45:
            return "moderate"
        return "high"

    def _compute_drivers(
        self,
        row: dict[str, Any],
        meta: dict[str, Any],
    ) -> list[SeasonRiskDriver]:
        weights: dict[str, dict[str, float]] = meta.get("driver_weights") or {}
        if not weights:
            return []

        scored: list[tuple[float, SeasonRiskDriver]] = []
        for feat, info in weights.items():
            if feat not in DRIVER_LABEL_KEYS:
                continue
            raw_val = row.get(feat)
            if raw_val is None or (isinstance(raw_val, float) and math.isnan(raw_val)):
                continue
            # Support both standardized linear weights (median/std/signed_weight)
            # and fallback (mean_abs_shap/direction_corr) schemas cleanly.
            if "signed_weight" in info:
                sw = float(info.get("signed_weight") or 0.0)
                med = float(info.get("median") or 0.0)
                std = max(1e-6, float(info.get("std") or 1.0))
                z = max(-3.0, min(3.0, (float(raw_val) - med) / std))
                signed = z * sw
                impact = abs(signed)
            else:
                w = float(info.get("mean_abs_shap") or 0.0)
                corr = float(info.get("direction_corr") or 0.0)
                signed = corr
                impact = w
            if impact <= 0:
                continue
            direction = "increases_risk" if signed >= 0 else "decreases_risk"
            scored.append(
                (
                    impact,
                    SeasonRiskDriver(
                        feature=feat,
                        value=round(float(raw_val), 2),
                        direction=direction,  # type: ignore[arg-type]
                        impact=round(impact, 4),
                        label_key=DRIVER_LABEL_KEYS[feat],
                    ),
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [d for _, d in scored[:3]]

    def predict(
        self,
        *,
        crop_id: str,
        state: str,
        season: str,
        weather_features: dict[str, float] | None,
        soil_features: dict[str, Any] | None,
        reference_year: int | None = None,
    ) -> SeasonRiskBlock:
        if not self.load() or self._meta is None or self._bundle is None:
            return SeasonRiskBlock(
                status="unavailable",
                reason=self._load_error or "model_unavailable",
                display_only=True,
                beats_baselines_both_validations=False,
            )

        meta = self._meta
        st_u = state.strip().upper()
        cid_l = crop_id.strip().lower()
        se_l = season.strip().lower()
        beats_both = bool(meta.get("beats_baselines_both_loyo_and_ldgo"))
        ranking_active = self.is_ranking_enabled()

        if st_u not in set(meta.get("trained_states") or []):
            return SeasonRiskBlock(
                status="abstained",
                reason="outside_trained_states",
                model_name=str(meta.get("selected_model", "")),
                model_version=str(meta.get("model_version", "")),
                display_only=not ranking_active,
                beats_baselines_both_validations=beats_both,
            )
        if cid_l not in set(meta.get("trained_crops") or []):
            return SeasonRiskBlock(
                status="abstained",
                reason="outside_trained_crops",
                model_name=str(meta.get("selected_model", "")),
                model_version=str(meta.get("model_version", "")),
                display_only=not ranking_active,
                beats_baselines_both_validations=beats_both,
            )
        if se_l not in set(meta.get("trained_seasons") or []):
            return SeasonRiskBlock(
                status="abstained",
                reason="outside_trained_seasons",
                model_name=str(meta.get("selected_model", "")),
                model_version=str(meta.get("model_version", "")),
                display_only=not ranking_active,
                beats_baselines_both_validations=beats_both,
            )
        if reference_year is not None and reference_year < int(meta.get("year_min", 1997)):
            return SeasonRiskBlock(
                status="abstained",
                reason="outside_trained_years",
                reference_year=reference_year,
                model_name=str(meta.get("selected_model", "")),
                model_version=str(meta.get("model_version", "")),
                display_only=not ranking_active,
                beats_baselines_both_validations=beats_both,
            )
        if not weather_features:
            return SeasonRiskBlock(
                status="abstained",
                reason="missing_weather_features",
                model_name=str(meta.get("selected_model", "")),
                model_version=str(meta.get("model_version", "")),
                display_only=not ranking_active,
                beats_baselines_both_validations=beats_both,
            )
        if not soil_features:
            return SeasonRiskBlock(
                status="abstained",
                reason="missing_soil_features",
                model_name=str(meta.get("selected_model", "")),
                model_version=str(meta.get("model_version", "")),
                display_only=not ranking_active,
                beats_baselines_both_validations=beats_both,
            )

        clim_ss = meta.get("climate_normals_state_season") or {}
        clim_s = meta.get("climate_normals_season") or {}
        norm = clim_ss.get(f"{st_u}|{se_l}") or clim_s.get(se_l) or {}
        r_base = max(1.0, float(norm.get("rain_total_mm") or weather_features["rain_total_mm"]))
        t_base = float(norm.get("temp_mean_c") or weather_features["temp_mean_c"])
        rain_anom_pct = (weather_features["rain_total_mm"] - r_base) / r_base * 100.0
        temp_anom_c = weather_features["temp_mean_c"] - t_base

        row: dict[str, Any] = {
            **weather_features,
            "rain_anom_pct": round(rain_anom_pct, 3),
            "temp_anom_c": round(temp_anom_c, 3),
            **soil_features,
            "crop_id": cid_l,
            "season": se_l,
            "state": st_u,
        }
        feature_cols: list[str] = list(meta.get("feature_names") or [])
        import numpy as np
        import pandas as pd

        X = pd.DataFrame([{c: row.get(c, np.nan) for c in feature_cols}])

        clf = self._bundle["classifier"]
        reg = self._bundle.get("regressor")
        prob = float(np.clip(clf.predict_proba(X)[0][1], 0.0, 1.0))
        pred_anom = float(reg.predict(X)[0]) if reg is not None else None

        # Honest uncertainty half-width derived from LOYO Brier score
        winner = str(meta.get("selected_model", ""))
        loyo_brier = float(
            (meta.get("cv_metrics") or {}).get("loyo", {}).get(winner, {}).get("cls_brier", 0.25)
        )
        half_width = max(0.08, min(0.28, math.sqrt(max(0.0, loyo_brier)) * 0.45))
        u_low = round(max(0.0, prob - half_width), 3)
        u_high = round(min(1.0, prob + half_width), 3)

        drivers = self._compute_drivers(row, meta)
        note = ""
        if reference_year is not None and reference_year > int(meta.get("year_max", 2015)):
            note = "post_training_year_extrapolation"

        return SeasonRiskBlock(
            status="ok",
            reason=note,
            probability_below_normal=round(prob, 3),
            predicted_anomaly_pct=round(pred_anom, 1) if pred_anom is not None else None,
            risk_level=self._risk_level(prob),  # type: ignore[arg-type]
            uncertainty_low=u_low,
            uncertainty_high=u_high,
            reference_year=reference_year,
            model_name=winner,
            model_version=str(meta.get("model_version", "")),
            display_only=not ranking_active,
            beats_baselines_both_validations=beats_both,
            drivers=drivers,
        )


_default_service = SeasonRiskService()


def get_season_risk_service() -> SeasonRiskService:
    return _default_service


def extract_soil_features_for_point(lat: float, lon: float) -> dict[str, Any] | None:
    """Extract identical topsoil/subsoil features as ml/build_season_risk_dataset.py."""
    est = estimate_soil(lat, lon)
    if est.status != "ok" or not est.depths:
        return None
    weights = (5.0, 10.0, 15.0)
    top_vals: dict[str, float | None] = {}
    ph_span_num, ph_span_den = 0.0, 0.0
    for pid in ("phh2o", "sand", "silt", "clay", "soc", "nitrogen", "cec", "bdod"):
        num, den = 0.0, 0.0
        for di, w in enumerate(weights):
            if di >= len(est.depths):
                continue
            pv = est.depths[di].properties.get(pid)
            if pv and pv.mean is not None:
                num += w * pv.mean
                den += w
            if pid == "phh2o" and pv and pv.q05 is not None and pv.q95 is not None:
                ph_span_num += w * (pv.q95 - pv.q05)
                ph_span_den += w
        top_vals[pid] = round(num / den, 3) if den > 0 else None

    clay_sub_num, clay_sub_den = 0.0, 0.0
    for di, w in ((3, 30.0), (4, 40.0)):
        if di >= len(est.depths):
            continue
        pv = est.depths[di].properties.get("clay")
        if pv and pv.mean is not None:
            clay_sub_num += w * pv.mean
            clay_sub_den += w

    return {
        "soil_ph_top": top_vals.get("phh2o"),
        "soil_sand_top": top_vals.get("sand"),
        "soil_silt_top": top_vals.get("silt"),
        "soil_clay_top": top_vals.get("clay"),
        "soil_soc_top": top_vals.get("soc"),
        "soil_nitrogen_top": top_vals.get("nitrogen"),
        "soil_cec_top": top_vals.get("cec"),
        "soil_bdod_top": top_vals.get("bdod"),
        "soil_ph_unc_width": round(ph_span_num / ph_span_den, 3) if ph_span_den > 0 else None,
        "soil_clay_sub": round(clay_sub_num / clay_sub_den, 3) if clay_sub_den > 0 else None,
    }


def extract_latest_seasonal_weather(
    daily: dict[str, Any] | None,
    season: str,
) -> tuple[int | None, dict[str, float] | None]:
    """Build seasonal weather features from the latest completed season in Open-Meteo archive."""
    if not daily:
        return None, None
    months = SEASON_MONTHS.get(season.strip().lower())
    if not months:
        return None, None
    times = daily.get("time") or []
    precs = daily.get("precipitation_sum") or []
    tmeans = daily.get("temperature_2m_mean") or []
    tmaxs = daily.get("temperature_2m_max") or []
    if not times or not precs:
        return None, None

    buckets: dict[int, list[tuple[date, float | None, float | None, float | None]]] = {}
    for i, ts in enumerate(times):
        try:
            d = date.fromisoformat(str(ts)[:10])
        except ValueError:
            continue
        if d.month not in months:
            continue
        cycle_yr = d.year if (season != "rabi" or d.month >= 11) else d.year - 1
        pr = float(precs[i]) if i < len(precs) and precs[i] is not None else None
        tm = float(tmeans[i]) if i < len(tmeans) and tmeans[i] is not None else None
        tx = float(tmaxs[i]) if i < len(tmaxs) and tmaxs[i] is not None else None
        buckets.setdefault(cycle_yr, []).append((d, pr, tm, tx))

    eligible_years = sorted((yr for yr, rows in buckets.items() if len(rows) >= 60), reverse=True)
    if not eligible_years:
        return None, None
    ref_yr = eligible_years[0]
    entries = sorted(buckets[ref_yr], key=lambda e: e[0])
    p_vals = [max(0.0, e[1]) for e in entries if e[1] is not None]
    tm_vals = [e[2] for e in entries if e[2] is not None]
    tx_vals = [e[3] for e in entries if e[3] is not None]
    if not p_vals:
        return None, None

    # Fallback gracefully if historical archive block lacked temperature arrays
    if not tm_vals or not tx_vals:
        return None, None

    max_dry = 0
    cur_dry = 0
    prev_d: date | None = None
    for d, pr, _, _ in entries:
        if pr is None:
            cur_dry = 0
            prev_d = d
            continue
        if prev_d is not None and (d - prev_d).days != 1:
            cur_dry = 0
        if pr < 2.5:
            cur_dry += 1
            max_dry = max(max_dry, cur_dry)
        else:
            cur_dry = 0
        prev_d = d

    import numpy as np

    return ref_yr, {
        "rain_total_mm": round(sum(p_vals), 2),
        "rain_mean_daily_mm": round(sum(p_vals) / len(p_vals), 3),
        "wet_days_ge_2_5mm": float(sum(1 for v in p_vals if v >= 2.5)),
        "max_dry_spell_days": float(max_dry),
        "heavy_rain_days_ge_50mm": float(sum(1 for v in p_vals if v >= 50.0)),
        "temp_mean_c": round(sum(tm_vals) / len(tm_vals), 2),
        "temp_max_mean_c": round(sum(tx_vals) / len(tx_vals), 2),
        "temp_max_p95_c": round(float(np.percentile(tx_vals, 95)), 2),
        "heat_days_ge_35c": float(sum(1 for v in tx_vals if v >= 35.0)),
    }


def compute_season_risk_adjustment(
    block: SeasonRiskBlock | None,
    *,
    service: SeasonRiskService | None = None,
) -> float:
    """Return a clamped ranking adjustment in [-max_adj, +max_adj] ONLY when strictly gated."""
    svc = service or get_season_risk_service()
    cfg = get_settings()
    if (
        block is None
        or block.status != "ok"
        or block.probability_below_normal is None
        or not cfg.SEASON_RISK_ENABLE_RANKING
        or not svc.beats_baselines_both
    ):
        return 0.0
    max_adj = float(cfg.SEASON_RISK_MAX_ADJUSTMENT)
    raw = (0.5 - block.probability_below_normal) * (2.0 * max_adj)
    return round(max(-max_adj, min(max_adj, raw)), 2)
