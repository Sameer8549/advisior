"""Train & strictly validate the detrended yield-anomaly and below-normal season-risk models.

Implements:
- Zero-leakage in-fold detrending (`yield ~ year`) and weather-anomaly computation.
- Two baselines (`district_mean`, `linear_trend`) vs `RandomForest` and `HistGradientBoosting`.
- Dual anti-leakage CV: Leave-One-Year-Out (LOYO) + causal expanding-window audit +
  Leave-District-Group-Out (LDGO, grouped on parent district clusters from district_aliases.json).
- Precision, recall, F1, Brier score, ROC-AUC, 10-bin calibration curves, per-state fairness.
- Training-only SHAP TreeExplainer global & directional driver weights (`shap==0.51.0`).
- Strict version pinning in `backend/app/data/season_risk_meta.json` and compact joblib artifact.
- Writes `docs/MODEL_CARD.md` directly from measured validation outputs (never invented numbers).
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import scipy
import shap
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    brier_score_loss,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder

REPO_ROOT = Path(__file__).resolve().parent.parent
ML_DATA_DIR = REPO_ROOT / "ml" / "data"
DATASET_PATH = ML_DATA_DIR / "season_risk_dataset.csv.gz"
BACKEND_DATA_DIR = REPO_ROOT / "backend" / "app" / "data"
MODEL_OUT = BACKEND_DATA_DIR / "season_risk_model.joblib"
META_OUT = BACKEND_DATA_DIR / "season_risk_meta.json"
METRICS_OUT = REPO_ROOT / "ml" / "season_risk_metrics.json"
MODEL_CARD_OUT = REPO_ROOT / "docs" / "MODEL_CARD.md"

RANDOM_SEED = 42
MIN_SERIES_YEARS = 6
BELOW_NORMAL_THRESHOLD_PCT = -10.0
ANOMALY_CLIP_PCT = 80.0
ALLOWED_WEATHER_SOURCE = "open_meteo_archive"


def assert_single_weather_source(
    df: pd.DataFrame,
    expected_source: str = ALLOWED_WEATHER_SOURCE,
) -> str:
    """Fail loudly if any training dataset aggregates rows from multiple weather sources."""
    if "source" not in df.columns:
        raise ValueError(
            "Dataset missing required 'source' column; refusing to aggregate weather."
        )
    sources = sorted(str(s).strip() for s in df["source"].dropna().unique())
    if df["source"].isna().any():
        raise ValueError(
            "Dataset contains null 'source' values; refusing to aggregate weather."
        )
    if len(sources) != 1 or sources[0] != expected_source:
        raise ValueError(
            f"Mixed or unexpected weather sources detected: {sources}; expected solely ['{expected_source}']."
        )
    return sources[0]


WEATHER_RAW_FEATURES = [
    "rain_total_mm",
    "rain_mean_daily_mm",
    "wet_days_ge_2_5mm",
    "max_dry_spell_days",
    "heavy_rain_days_ge_50mm",
    "temp_mean_c",
    "temp_max_mean_c",
    "temp_max_p95_c",
    "heat_days_ge_35c",
]
WEATHER_ANOM_FEATURES = ["rain_anom_pct", "temp_anom_c"]
SOIL_FEATURES = [
    "soil_ph_top",
    "soil_sand_top",
    "soil_silt_top",
    "soil_clay_top",
    "soil_soc_top",
    "soil_nitrogen_top",
    "soil_cec_top",
    "soil_bdod_top",
    "soil_ph_unc_width",
    "soil_clay_sub",
]
CAT_FEATURES = ["crop_id", "season", "state"]
NUMERIC_FEATURES = [*WEATHER_RAW_FEATURES, *WEATHER_ANOM_FEATURES, *SOIL_FEATURES]
ALL_FEATURES = [*NUMERIC_FEATURES, *CAT_FEATURES]


def _fit_group_stats(train_df: pd.DataFrame) -> dict[str, Any]:
    """Fit mean yield, linear trend (a + b*year), and climate means strictly on training fold."""
    # Linear trend per (district_key, crop_id, season)
    trend_dcs: dict[tuple[str, str, str], tuple[float, float]] = {}
    mean_dcs: dict[tuple[str, str, str], float] = {}
    for key, grp in train_df.groupby(["district_key", "crop_id", "season"], sort=False):
        yrs = grp["year"].to_numpy(dtype=np.float64)
        ys = grp["yield_kg_ha"].to_numpy(dtype=np.float64)
        mean_y = float(np.mean(ys))
        mean_dcs[key] = mean_y
        if len(yrs) >= 3 and np.std(yrs) > 0:
            slope, intercept = np.polyfit(yrs, ys, 1)
            trend_dcs[key] = (float(intercept), float(slope))
        else:
            trend_dcs[key] = (mean_y, 0.0)

    # State-level fallback (for unseen districts in LDGO)
    trend_scs: dict[tuple[str, str, str], tuple[float, float]] = {}
    mean_scs: dict[tuple[str, str, str], float] = {}
    for key, grp in train_df.groupby(["state", "crop_id", "season"], sort=False):
        yrs = grp["year"].to_numpy(dtype=np.float64)
        ys = grp["yield_kg_ha"].to_numpy(dtype=np.float64)
        mean_y = float(np.mean(ys))
        mean_scs[key] = mean_y
        if len(yrs) >= 3 and np.std(yrs) > 0:
            slope, intercept = np.polyfit(yrs, ys, 1)
            trend_scs[key] = (float(intercept), float(slope))
        else:
            trend_scs[key] = (mean_y, 0.0)

    # Crop-season fallback
    mean_cs = {
        k: float(v)
        for k, v in train_df.groupby(["crop_id", "season"])["yield_kg_ha"]
        .mean()
        .items()
    }
    global_mean_y = float(train_df["yield_kg_ha"].mean())

    # Climate normals per (district_key, season), fallback (state, season), fallback season
    clim_ds = (
        train_df.groupby(["district_key", "season"])[["rain_total_mm", "temp_mean_c"]]
        .mean()
        .to_dict("index")
    )
    clim_ss = (
        train_df.groupby(["state", "season"])[["rain_total_mm", "temp_mean_c"]]
        .mean()
        .to_dict("index")
    )
    clim_s = (
        train_df.groupby("season")[["rain_total_mm", "temp_mean_c"]]
        .mean()
        .to_dict("index")
    )

    return {
        "trend_dcs": trend_dcs,
        "mean_dcs": mean_dcs,
        "trend_scs": trend_scs,
        "mean_scs": mean_scs,
        "mean_cs": mean_cs,
        "global_mean_y": global_mean_y,
        "clim_ds": clim_ds,
        "clim_ss": clim_ss,
        "clim_s": clim_s,
    }


def _apply_fold_stats(df: pd.DataFrame, stats: dict[str, Any]) -> pd.DataFrame:
    """Transform a split strictly using training-fold trends and climate normals (zero leakage)."""
    out = df.copy()
    dks = out["district_key"].tolist()
    sts = out["state"].tolist()
    cids = out["crop_id"].tolist()
    seas = out["season"].tolist()
    yrs = out["year"].to_numpy(dtype=np.float64)
    ylds = out["yield_kg_ha"].to_numpy(dtype=np.float64)
    rains = out["rain_total_mm"].to_numpy(dtype=np.float64)
    temps = out["temp_mean_c"].to_numpy(dtype=np.float64)

    trend_preds = np.empty(len(out), dtype=np.float64)
    mean_preds = np.empty(len(out), dtype=np.float64)
    rain_anom = np.empty(len(out), dtype=np.float64)
    temp_anom = np.empty(len(out), dtype=np.float64)

    t_dcs = stats["trend_dcs"]
    m_dcs = stats["mean_dcs"]
    t_scs = stats["trend_scs"]
    m_scs = stats["mean_scs"]
    m_cs = stats["mean_cs"]
    g_mean = stats["global_mean_y"]
    c_ds = stats["clim_ds"]
    c_ss = stats["clim_ss"]
    c_s = stats["clim_s"]

    for i in range(len(out)):
        dk, st, cid, se, yr = dks[i], sts[i], cids[i], seas[i], yrs[i]
        k_dcs = (dk, cid, se)
        k_scs = (st, cid, se)
        if k_dcs in t_dcs:
            a, b = t_dcs[k_dcs]
            tp = a + b * yr
            mp = m_dcs[k_dcs]
        elif k_scs in t_scs:
            a, b = t_scs[k_scs]
            tp = a + b * yr
            mp = m_scs[k_scs]
        else:
            tp = m_cs.get((cid, se), g_mean)
            mp = tp
        # Guard against negative linear extrapolation on short noisy series
        trend_preds[i] = max(0.25 * mp, tp)
        mean_preds[i] = max(1.0, mp)

        norm_clim = c_ds.get((dk, se)) or c_ss.get((st, se)) or c_s.get(se)
        r_base = max(1.0, float(norm_clim["rain_total_mm"]))
        t_base = float(norm_clim["temp_mean_c"])
        rain_anom[i] = (rains[i] - r_base) / r_base * 100.0
        temp_anom[i] = temps[i] - t_base

    raw_anom = (ylds - trend_preds) / np.maximum(trend_preds, 1.0) * 100.0
    anom_clipped = np.clip(raw_anom, -ANOMALY_CLIP_PCT, ANOMALY_CLIP_PCT)
    out["trend_pred_kg_ha"] = trend_preds
    out["mean_pred_kg_ha"] = mean_preds
    out["rain_anom_pct"] = np.round(rain_anom, 3)
    out["temp_anom_c"] = np.round(temp_anom, 3)
    out["yield_anomaly_pct"] = np.round(anom_clipped, 3)
    out["below_normal"] = (raw_anom <= BELOW_NORMAL_THRESHOLD_PCT).astype(int)
    return out


def _make_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("num", SimpleImputer(strategy="median"), NUMERIC_FEATURES),
            (
                "cat",
                OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
                CAT_FEATURES,
            ),
        ],
        remainder="drop",
    )


def _make_models(seed: int = RANDOM_SEED) -> dict[str, tuple[Pipeline, Pipeline]]:
    return {
        "random_forest": (
            Pipeline(
                [
                    ("prep", _make_preprocessor()),
                    (
                        "est",
                        RandomForestRegressor(
                            n_estimators=100,
                            max_depth=8,
                            min_samples_leaf=8,
                            random_state=seed,
                            n_jobs=-1,
                        ),
                    ),
                ]
            ),
            Pipeline(
                [
                    ("prep", _make_preprocessor()),
                    (
                        "est",
                        RandomForestClassifier(
                            n_estimators=100,
                            max_depth=8,
                            min_samples_leaf=8,
                            class_weight="balanced_subsample",
                            random_state=seed,
                            n_jobs=-1,
                        ),
                    ),
                ]
            ),
        ),
        "hist_gradient_boosting": (
            Pipeline(
                [
                    ("prep", _make_preprocessor()),
                    (
                        "est",
                        HistGradientBoostingRegressor(
                            max_iter=120,
                            max_depth=4,
                            learning_rate=0.06,
                            l2_regularization=2.0,
                            min_samples_leaf=20,
                            random_state=seed,
                        ),
                    ),
                ]
            ),
            Pipeline(
                [
                    ("prep", _make_preprocessor()),
                    (
                        "est",
                        HistGradientBoostingClassifier(
                            max_iter=120,
                            max_depth=4,
                            learning_rate=0.06,
                            l2_regularization=2.0,
                            min_samples_leaf=20,
                            random_state=seed,
                        ),
                    ),
                ]
            ),
        ),
    }


def _calibration_bins(
    y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10
) -> list[dict[str, Any]]:
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    bins: list[dict[str, Any]] = []
    for i in range(n_bins):
        lo, hi = float(edges[i]), float(edges[i + 1])
        mask = (y_prob >= lo) & (y_prob <= hi if i == n_bins - 1 else y_prob < hi)
        cnt = int(mask.sum())
        if cnt == 0:
            continue
        bins.append(
            {
                "bin": f"{lo:.1f}-{hi:.1f}",
                "count": cnt,
                "mean_pred": round(float(np.mean(y_prob[mask])), 4),
                "empirical_rate": round(float(np.mean(y_true[mask])), 4),
            }
        )
    return bins


def _score_predictions(
    y_anom: np.ndarray,
    y_cls: np.ndarray,
    pred_anom: np.ndarray,
    pred_prob: np.ndarray,
) -> dict[str, Any]:
    pred_prob_c = np.clip(pred_prob, 0.0, 1.0)
    pred_lbl = (pred_prob_c >= 0.5).astype(int)
    auc = (
        float(roc_auc_score(y_cls, pred_prob_c)) if len(np.unique(y_cls)) > 1 else None
    )
    return {
        "n": len(y_cls),
        "positive_rate": round(float(np.mean(y_cls)), 4),
        "reg_mae_pct_pts": round(float(mean_absolute_error(y_anom, pred_anom)), 3),
        "reg_r2": round(float(r2_score(y_anom, pred_anom)), 4),
        "cls_precision": round(
            float(precision_score(y_cls, pred_lbl, zero_division=0)), 4
        ),
        "cls_recall": round(float(recall_score(y_cls, pred_lbl, zero_division=0)), 4),
        "cls_f1": round(float(f1_score(y_cls, pred_lbl, zero_division=0)), 4),
        "cls_brier": round(float(brier_score_loss(y_cls, pred_prob_c)), 4),
        "cls_roc_auc": round(auc, 4) if auc is not None else None,
        "calibration_bins": _calibration_bins(y_cls, pred_prob_c),
    }


def _baseline_probs(
    train_p: pd.DataFrame,
    val_p: pd.DataFrame,
    kind: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (pred_anom_pct, pred_prob_below_normal) for district_mean or linear_trend baseline."""
    global_rate = float(train_p["below_normal"].mean())
    rate_dcs = (
        train_p.groupby(["district_key", "crop_id", "season"])["below_normal"]
        .mean()
        .to_dict()
    )
    rate_cs = train_p.groupby(["crop_id", "season"])["below_normal"].mean().to_dict()

    probs = np.empty(len(val_p), dtype=np.float64)
    if kind == "district_mean":
        ylds = val_p["yield_kg_ha"].to_numpy(dtype=np.float64)
        mp = val_p["mean_pred_kg_ha"].to_numpy(dtype=np.float64)
        tp = val_p["trend_pred_kg_ha"].to_numpy(dtype=np.float64)
        # Convert district_mean forecast into the same anomaly-vs-trend scale for fair MAE/R2
        pred_anom = np.clip(
            (mp - tp) / np.maximum(tp, 1.0) * 100.0, -ANOMALY_CLIP_PCT, ANOMALY_CLIP_PCT
        )
        _ = ylds
    else:
        pred_anom = np.zeros(len(val_p), dtype=np.float64)

    for i, row in enumerate(val_p.itertuples(index=False)):
        k_dcs = (row.district_key, row.crop_id, row.season)
        k_cs = (row.crop_id, row.season)
        probs[i] = float(rate_dcs.get(k_dcs, rate_cs.get(k_cs, global_rate)))
    return pred_anom, probs


def run_cv_splits(
    df: pd.DataFrame,
    splits: list[tuple[str, np.ndarray, np.ndarray]],
    seed: int = RANDOM_SEED,
) -> dict[str, Any]:
    """Evaluate baselines + RF + HGB across explicit (name, train_idx, val_idx) folds."""
    model_names = (
        "district_mean",
        "linear_trend",
        "random_forest",
        "hist_gradient_boosting",
    )
    y_anom_all: list[np.ndarray] = []
    y_cls_all: list[np.ndarray] = []
    states_all: list[np.ndarray] = []
    crops_all: list[np.ndarray] = []
    preds_anom: dict[str, list[np.ndarray]] = {m: [] for m in model_names}
    preds_prob: dict[str, list[np.ndarray]] = {m: [] for m in model_names}

    for _fold_name, tr_idx, va_idx in splits:
        tr_raw = df.iloc[tr_idx]
        va_raw = df.iloc[va_idx]
        if len(tr_raw) < 100 or len(va_raw) == 0:
            continue
        stats = _fit_group_stats(tr_raw)
        tr_p = _apply_fold_stats(tr_raw, stats)
        va_p = _apply_fold_stats(va_raw, stats)

        y_anom_all.append(va_p["yield_anomaly_pct"].to_numpy(dtype=np.float64))
        y_cls_all.append(va_p["below_normal"].to_numpy(dtype=int))
        states_all.append(va_p["state"].to_numpy())
        crops_all.append(va_p["crop_id"].to_numpy())

        for base_name in ("district_mean", "linear_trend"):
            ba, bp = _baseline_probs(tr_p, va_p, base_name)
            preds_anom[base_name].append(ba)
            preds_prob[base_name].append(bp)

        X_tr = tr_p[ALL_FEATURES]
        X_va = va_p[ALL_FEATURES]
        y_tr_anom = tr_p["yield_anomaly_pct"].to_numpy(dtype=np.float64)
        y_tr_cls = tr_p["below_normal"].to_numpy(dtype=int)

        models = _make_models(seed=seed)
        for m_name, (reg, clf) in models.items():
            reg.fit(X_tr, y_tr_anom)
            clf.fit(X_tr, y_tr_cls)
            preds_anom[m_name].append(reg.predict(X_va))
            preds_prob[m_name].append(clf.predict_proba(X_va)[:, 1])

    ya = np.concatenate(y_anom_all)
    yc = np.concatenate(y_cls_all)
    st_arr = np.concatenate(states_all)
    cr_arr = np.concatenate(crops_all)

    summary: dict[str, Any] = {}
    for m in model_names:
        pa = np.concatenate(preds_anom[m])
        pp = np.concatenate(preds_prob[m])
        entry = _score_predictions(ya, yc, pa, pp)
        fairness: dict[str, Any] = {}
        for st in sorted(np.unique(st_arr)):
            mask = st_arr == st
            if mask.sum() >= 20:
                fairness[str(st)] = {
                    "n": int(mask.sum()),
                    "brier": round(
                        float(brier_score_loss(yc[mask], np.clip(pp[mask], 0, 1))), 4
                    ),
                    "mae": round(float(mean_absolute_error(ya[mask], pa[mask])), 3),
                    "positive_rate": round(float(np.mean(yc[mask])), 4),
                }
        entry["fairness_by_state"] = fairness
        per_crop: dict[str, Any] = {}
        for cr in sorted(np.unique(cr_arr)):
            mask = cr_arr == cr
            if mask.sum() >= 20:
                per_crop[str(cr)] = {
                    "n": int(mask.sum()),
                    "brier": round(
                        float(brier_score_loss(yc[mask], np.clip(pp[mask], 0, 1))), 4
                    ),
                    "mae": round(float(mean_absolute_error(ya[mask], pa[mask])), 3),
                }
        entry["by_crop"] = per_crop
        summary[m] = entry
    return summary


def build_loyo_splits(df: pd.DataFrame) -> list[tuple[str, np.ndarray, np.ndarray]]:
    splits: list[tuple[str, np.ndarray, np.ndarray]] = []
    years = sorted(int(y) for y in df["year"].unique())
    yr_vals = df["year"].to_numpy(dtype=int)
    for y in years:
        va_idx = np.where(yr_vals == y)[0]
        tr_idx = np.where(yr_vals != y)[0]
        if len(va_idx) >= 50 and len(tr_idx) >= 500:
            splits.append((f"loyo_{y}", tr_idx, va_idx))
    return splits


def build_causal_splits(
    df: pd.DataFrame, start_val_year: int = 2008
) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """Strict expanding-window future-only audit (train strictly year < y, validate year == y)."""
    splits: list[tuple[str, np.ndarray, np.ndarray]] = []
    years = sorted(int(y) for y in df["year"].unique() if int(y) >= start_val_year)
    yr_vals = df["year"].to_numpy(dtype=int)
    for y in years:
        va_idx = np.where(yr_vals == y)[0]
        tr_idx = np.where(yr_vals < y)[0]
        if len(va_idx) >= 50 and len(tr_idx) >= 500:
            splits.append((f"causal_{y}", tr_idx, va_idx))
    return splits


def build_ldgo_splits(
    df: pd.DataFrame, n_splits: int = 5
) -> list[tuple[str, np.ndarray, np.ndarray]]:
    groups = df["district_group"].to_numpy()
    gkf = GroupKFold(n_splits=n_splits)
    splits: list[tuple[str, np.ndarray, np.ndarray]] = []
    for fi, (tr_idx, va_idx) in enumerate(gkf.split(df, groups=groups)):
        # Hard leakage assertion: zero shared parent district clusters
        assert set(groups[tr_idx]).isdisjoint(set(groups[va_idx]))
        splits.append((f"ldgo_{fi}", tr_idx, va_idx))
    return splits


def _compute_shap_summary(
    clf_pipe: Pipeline,
    X_full: pd.DataFrame,
    seed: int = RANDOM_SEED,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, float]]]:
    """Compute global SHAP importances and signed directional weights for lightweight runtime drivers."""
    rng = np.random.default_rng(seed)
    n_sample = min(500, len(X_full))
    idx = rng.choice(len(X_full), size=n_sample, replace=False)
    X_sub = X_full.iloc[idx]
    prep = clf_pipe.named_steps["prep"]
    est = clf_pipe.named_steps["est"]
    X_enc = prep.transform(X_sub)

    explainer = shap.TreeExplainer(est)
    shap_vals = explainer.shap_values(X_enc)
    if isinstance(shap_vals, list):
        arr = np.asarray(shap_vals[1], dtype=np.float64)
    else:
        arr = np.asarray(shap_vals, dtype=np.float64)
        if arr.ndim == 3:
            arr = arr[:, :, 1]

    global_list: list[dict[str, Any]] = []
    driver_weights: dict[str, dict[str, float]] = {}
    for ci, fname in enumerate(ALL_FEATURES):
        sv = arr[:, ci]
        mean_abs = float(np.mean(np.abs(sv)))
        fv = np.asarray(X_enc[:, ci], dtype=np.float64)
        if np.std(fv) > 1e-8 and np.std(sv) > 1e-8:
            corr = float(np.corrcoef(fv, sv)[0, 1])
            signed_slope = float(np.sign(corr) * mean_abs)
        else:
            corr = 0.0
            signed_slope = 0.0
        global_list.append(
            {
                "feature": fname,
                "mean_abs_shap": round(mean_abs, 5),
                "direction_corr": round(corr, 4),
            }
        )
        if fname in NUMERIC_FEATURES:
            driver_weights[fname] = {
                "median": round(
                    float(np.nanmedian(X_full[fname].to_numpy(dtype=np.float64))), 4
                ),
                "std": round(
                    max(
                        1e-6, float(np.nanstd(X_full[fname].to_numpy(dtype=np.float64)))
                    ),
                    4,
                ),
                "signed_weight": round(signed_slope, 5),
            }

    global_list.sort(key=lambda item: item["mean_abs_shap"], reverse=True)
    return global_list, driver_weights


def _write_model_card(meta: dict[str, Any]) -> None:
    loyo = meta["cv_metrics"]["loyo"]
    ldgo = meta["cv_metrics"]["ldgo"]
    causal = meta["cv_metrics"]["causal"]
    winner = meta["selected_model"]
    beats = meta["beats_baselines_both_loyo_and_ldgo"]

    def _rows(block: dict[str, Any]) -> list[str]:
        out = []
        for m in (
            "district_mean",
            "linear_trend",
            "random_forest",
            "hist_gradient_boosting",
        ):
            r = block[m]
            auc_s = f"{r['cls_roc_auc']:.4f}" if r["cls_roc_auc"] is not None else "n/a"
            out.append(
                f"| `{m}` | {r['reg_mae_pct_pts']:.3f} | {r['reg_r2']:.4f} | "
                f"{r['cls_precision']:.4f} | {r['cls_recall']:.4f} | {r['cls_f1']:.4f} | "
                f"{r['cls_brier']:.4f} | {auc_s} |"
            )
        return out

    lines = [
        "# Season-Risk Model Card (`docs/MODEL_CARD.md`)",
        "",
        f"- **Generated at:** `{meta['trained_at']}`",
        (
            f"- **Selected Model:** `{winner}` (`random_state={meta['random_seed']}`, "
            f"`{meta['model_size_kb']:.1f} KB`)"
        ),
        f"- **Beats Both Baselines (LOYO & LDGO):** **`{beats}`**",
        "- **Ranking Integration:** "
        + (
            "Enabled (capped `±10.0` pts via config)"
            if beats
            else "**Display-only** (`applied_to_ranking=false` because model did not beat "
            "both baselines in BOTH LOYO and LDGO)"
        ),
        "",
        "## 1. Intended Use & Out-of-Scope",
        (
            "- **Intended use:** Estimate historical-pattern probability of a **below-normal season** "
            "(`yield >= 10% below the district's own trend`) for supported South/West Indian states "
            "and crops, paired with plain-language drivers and honest uncertainty."
        ),
        (
            "- **Out-of-scope / abstention:** Automatically abstains outside trained states "
            f"({', '.join(meta['trained_states'])}), crops ({', '.join(meta['trained_crops'])}), "
            f"years (`< {meta['year_min']}`), missing weather/soil, or library version mismatch."
        ),
        (
            "- **Legacy Kaggle model (`ml/train.py` / `model.joblib`):** Retained strictly as a "
            "documented baseline experiment (`4` crops, synthetic/lab N-P-K-pH dataset). **Never used "
            "when farmer `soil_test` is supplied** because Kaggle NPK units do not match Soil Health "
            "Card units."
        ),
        "",
        "## 2. Training Data",
        (
            f"- **Rows used:** `{meta['n_rows']:,}` across `{meta['n_districts']}` matched districts "
            f"(`{meta['year_min']}–{meta['year_max']}`, minimum `{MIN_SERIES_YEARS}` years per "
            "district-crop-season series)."
        ),
        (
            "- See `ml/DATA_CARD.md` for full coverage tables, absent `irrigated_share`, and "
            "district split/rename notes."
        ),
        "",
        "## 3. Validation Metrics (No Random Splits)",
        "",
        "### Leave-One-Year-Out (`LOYO`)",
        "| Model | MAE (% pts) | R² | Precision | Recall | F1 | Brier ↓ | ROC-AUC |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        *_rows(loyo),
        "",
        "### Leave-District-Group-Out (`LDGO`, grouped on parent district clusters)",
        "| Model | MAE (% pts) | R² | Precision | Recall | F1 | Brier ↓ | ROC-AUC |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        *_rows(ldgo),
        "",
        "### Causal Expanding-Window Audit (`train year < val year`, `val >= 2008`)",
        "| Model | MAE (% pts) | R² | Precision | Recall | F1 | Brier ↓ | ROC-AUC |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        *_rows(causal),
        "",
        "## 4. Plain Assessment vs Baselines",
        (
            f"- LOYO Brier: `district_mean={loyo['district_mean']['cls_brier']:.4f}`, "
            f"`linear_trend={loyo['linear_trend']['cls_brier']:.4f}`, "
            f"`{winner}={loyo[winner]['cls_brier']:.4f}`."
        ),
        (
            f"- LDGO Brier: `district_mean={ldgo['district_mean']['cls_brier']:.4f}`, "
            f"`linear_trend={ldgo['linear_trend']['cls_brier']:.4f}`, "
            f"`{winner}={ldgo[winner]['cls_brier']:.4f}`."
        ),
        (
            f"- LOYO Reg MAE: `linear_trend={loyo['linear_trend']['reg_mae_pct_pts']:.3f}`, "
            f"`{winner}={loyo[winner]['reg_mae_pct_pts']:.3f}`."
        ),
        (
            f"- LDGO Reg MAE: `linear_trend={ldgo['linear_trend']['reg_mae_pct_pts']:.3f}`, "
            f"`{winner}={ldgo[winner]['reg_mae_pct_pts']:.3f}`."
        ),
        "",
        "## 5. Calibration Curve (`LOYO`, Selected Model)",
        "| Predicted Bin | Count | Mean Pred Prob | Empirical Shortfall Rate |",
        "| --- | ---: | ---: | ---: |",
        *[
            f"| `{b['bin']}` | {b['count']} | {b['mean_pred']:.4f} | {b['empirical_rate']:.4f} |"
            for b in loyo[winner]["calibration_bins"]
        ],
        "",
        "## 6. Per-State Fairness (`LOYO` & `LDGO` Selected Model)",
        "| State | LOYO n | LOYO Brier | LOYO MAE | LDGO n | LDGO Brier | LDGO MAE |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for st in meta["trained_states"]:
        lf = loyo[winner]["fairness_by_state"].get(st, {})
        df_s = ldgo[winner]["fairness_by_state"].get(st, {})
        lines.append(
            f"| {st} | {lf.get('n', 0)} | {lf.get('brier', 'n/a')} | {lf.get('mae', 'n/a')} | "
            f"{df_s.get('n', 0)} | {df_s.get('brier', 'n/a')} | {df_s.get('mae', 'n/a')} |"
        )

    lines += [
        "",
        "## 7. Global SHAP Drivers (`shap.TreeExplainer`, top 10)",
        "| Feature | Mean `|SHAP|` | Direction Corr (+ increases risk) |",
        "| --- | ---: | ---: |",
        *[
            f"| `{item['feature']}` | {item['mean_abs_shap']:.5f} | {item['direction_corr']:+.4f} |"
            for item in meta["shap_global_importance"][:10]
        ],
        "",
        "## 8. Failure Cases & Limits",
        (
            "- **Missing irrigation & management data:** `data.gov.in` APY lacks irrigated area share, "
            "seed variety, sowing date, and pest/disease outbreaks — shocks from pests or canal cuts "
            "cannot be explained by centroid weather + SoilGrids alone."
        ),
        (
            "- **Point-centroid weather smoothing:** Coastal/Western Ghats districts (e.g., Dakshina "
            "Kannada, Udupi, Kodagu) have sharp rainfall gradients poorly captured by one centroid cell."
        ),
        (
            "- **District splits & APY truncation:** Official APY series end in `2014–2015`; climate "
            "shifts and new cultivars after `2015` are outside the training distribution."
        ),
        "",
        "## 9. Pinned Library Versions (Refuses to Load on Mismatch)",
        f"- `scikit-learn=={meta['sklearn_version']}`",
        f"- `numpy=={meta['numpy_version']}`",
        f"- `pandas=={meta['pandas_version']}`",
        f"- `joblib=={meta['joblib_version']}`",
        f"- `scipy=={meta['scipy_version']}`",
        f"- `shap=={meta['shap_version']}` (training/explainability only)",
    ]
    MODEL_CARD_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def train_and_save(
    dataset_path: Path = DATASET_PATH, seed: int = RANDOM_SEED
) -> dict[str, Any]:
    if not dataset_path.is_file():
        raise FileNotFoundError(
            f"Dataset not found: {dataset_path}. Run ml/build_season_risk_dataset.py."
        )

    raw_df = pd.read_csv(dataset_path)
    assert_single_weather_source(raw_df)
    # Require >= MIN_SERIES_YEARS valid observations per (district, crop, season)
    counts = raw_df.groupby(["district_key", "crop_id", "season"])["year"].transform(
        "count"
    )
    df = raw_df.loc[counts >= MIN_SERIES_YEARS].copy().reset_index(drop=True)
    print(
        f"Filtered to {len(df):,} rows ({df['district_key'].nunique()} districts, "
        f"{df['crop_id'].nunique()} crops, {df['state'].nunique()} states)."
    )

    loyo_splits = build_loyo_splits(df)
    ldgo_splits = build_ldgo_splits(df, n_splits=5)
    causal_splits = build_causal_splits(df, start_val_year=2008)

    loyo_metrics = run_cv_splits(df, loyo_splits, seed=seed)
    ldgo_metrics = run_cv_splits(df, ldgo_splits, seed=seed)
    causal_metrics = run_cv_splits(df, causal_splits, seed=seed)

    # Choose best ML classifier strictly by average LOYO + LDGO Brier score
    cands = ("hist_gradient_boosting", "random_forest")
    winner = min(
        cands,
        key=lambda m: (
            (loyo_metrics[m]["cls_brier"] + ldgo_metrics[m]["cls_brier"]) / 2.0
        ),
    )

    beats_loyo_brier = (
        loyo_metrics[winner]["cls_brier"] < loyo_metrics["district_mean"]["cls_brier"]
        and loyo_metrics[winner]["cls_brier"]
        < loyo_metrics["linear_trend"]["cls_brier"]
    )
    beats_ldgo_brier = (
        ldgo_metrics[winner]["cls_brier"] < ldgo_metrics["district_mean"]["cls_brier"]
        and ldgo_metrics[winner]["cls_brier"]
        < ldgo_metrics["linear_trend"]["cls_brier"]
    )
    beats_both = bool(beats_loyo_brier and beats_ldgo_brier)

    # Fit final artifact on full filtered dataset (strictly using fit_group_stats + apply_fold_stats)
    full_stats = _fit_group_stats(df)
    full_p = _apply_fold_stats(df, full_stats)
    X_full = full_p[ALL_FEATURES]
    y_full_anom = full_p["yield_anomaly_pct"].to_numpy(dtype=np.float64)
    y_full_cls = full_p["below_normal"].to_numpy(dtype=int)

    reg_final, clf_final = _make_models(seed=seed)[winner]
    reg_final.fit(X_full, y_full_anom)
    clf_final.fit(X_full, y_full_cls)

    shap_global, driver_weights = _compute_shap_summary(clf_final, X_full, seed=seed)

    # Compact climate normals for runtime anomaly computation
    clim_ss = {
        f"{st}|{se}": {
            "rain_total_mm": round(float(vals["rain_total_mm"]), 2),
            "temp_mean_c": round(float(vals["temp_mean_c"]), 2),
        }
        for (st, se), vals in full_stats["clim_ss"].items()
    }
    clim_s = {
        str(se): {
            "rain_total_mm": round(float(vals["rain_total_mm"]), 2),
            "temp_mean_c": round(float(vals["temp_mean_c"]), 2),
        }
        for se, vals in full_stats["clim_s"].items()
    }

    BACKEND_DATA_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"regressor": reg_final, "classifier": clf_final}, MODEL_OUT, compress=3
    )
    size_kb = MODEL_OUT.stat().st_size / 1024.0

    meta: dict[str, Any] = {
        "model_version": "1.0.0",
        "selected_model": winner,
        "random_seed": seed,
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "target_definition": (
            f"below_normal=1 if detrended yield_anomaly_pct <= {BELOW_NORMAL_THRESHOLD_PCT}%"
        ),
        "n_rows": len(df),
        "n_districts": int(df["district_key"].nunique()),
        "year_min": int(df["year"].min()),
        "year_max": int(df["year"].max()),
        "trained_states": sorted(df["state"].unique().tolist()),
        "trained_crops": sorted(df["crop_id"].unique().tolist()),
        "trained_seasons": sorted(df["season"].unique().tolist()),
        "feature_names": ALL_FEATURES,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CAT_FEATURES,
        "model_size_kb": round(size_kb, 1),
        "sklearn_version": sklearn.__version__,
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "joblib_version": joblib.__version__,
        "scipy_version": scipy.__version__,
        "shap_version": shap.__version__,
        "beats_baselines_both_loyo_and_ldgo": beats_both,
        "cv_metrics": {
            "loyo": loyo_metrics,
            "ldgo": ldgo_metrics,
            "causal": causal_metrics,
        },
        "shap_global_importance": shap_global,
        "driver_weights": driver_weights,
        "climate_normals_state_season": clim_ss,
        "climate_normals_season": clim_s,
    }
    META_OUT.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    METRICS_OUT.write_text(
        json.dumps(meta["cv_metrics"], indent=2) + "\n", encoding="utf-8"
    )
    _write_model_card(meta)
    print(
        f"Saved {MODEL_OUT.name} ({size_kb:.1f} KB), winner={winner}, "
        f"beats_both={beats_both} | LOYO Brier={loyo_metrics[winner]['cls_brier']:.4f} | "
        f"LDGO Brier={ldgo_metrics[winner]['cls_brier']:.4f}"
    )
    return meta


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Train season-risk anomaly & shortfall models."
    )
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    args = parser.parse_args()
    train_and_save(dataset_path=args.dataset, seed=args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
