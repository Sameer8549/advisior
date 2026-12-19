"""Unit & anti-leakage tests for the season-risk ML pipeline and runtime inference service."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from app.schemas import RecommendRequest, Season, SoilTest, SoilType, WaterSource
from app.services.rules import recommend_crops
from app.services.season_risk import (
    DEFAULT_META_PATH,
    DEFAULT_MODEL_PATH,
    SeasonRiskService,
    compute_season_risk_adjustment,
    extract_soil_features_for_point,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ML_DIR = REPO_ROOT / "ml"
DATASET_PATH = ML_DIR / "data" / "season_risk_dataset.csv.gz"


def _sample_weather() -> dict[str, float]:
    return {
        "rain_total_mm": 612.0,
        "rain_mean_daily_mm": 4.0,
        "wet_days_ge_2_5mm": 42.0,
        "max_dry_spell_days": 11.0,
        "heavy_rain_days_ge_50mm": 1.0,
        "temp_mean_c": 26.2,
        "temp_max_mean_c": 31.1,
        "temp_max_p95_c": 34.4,
        "heat_days_ge_35c": 3.0,
    }


def _sample_soil() -> dict[str, float]:
    return {
        "soil_ph_top": 6.4,
        "soil_sand_top": 42.0,
        "soil_silt_top": 24.0,
        "soil_clay_top": 34.0,
        "soil_soc_top": 9.8,
        "soil_nitrogen_top": 1.1,
        "soil_cec_top": 18.2,
        "soil_bdod_top": 1.45,
        "soil_ph_unc_width": 1.3,
        "soil_clay_sub": 38.0,
    }


def test_model_artifact_compact_and_loads_cleanly() -> None:
    assert DEFAULT_MODEL_PATH.is_file()
    assert DEFAULT_META_PATH.is_file()
    assert DEFAULT_MODEL_PATH.stat().st_size < 5 * 1024 * 1024

    svc = SeasonRiskService()
    assert svc.load(force=True) is True
    assert svc.meta is not None
    assert svc.meta["model_version"] == "1.0.0"
    assert set(svc.meta["trained_crops"]) >= {"rice", "ragi", "cotton", "jowar"}


def test_version_mismatch_refuses_to_load(tmp_path: Path) -> None:
    bad_meta = json.loads(DEFAULT_META_PATH.read_text(encoding="utf-8"))
    bad_meta["sklearn_version"] = "0.0.1-mismatch"
    meta_file = tmp_path / "season_risk_meta.json"
    meta_file.write_text(json.dumps(bad_meta), encoding="utf-8")

    svc = SeasonRiskService(model_path=DEFAULT_MODEL_PATH, meta_path=meta_file)
    assert svc.load(force=True) is False
    assert "version_mismatch" in svc.load_error

    pred = svc.predict(
        crop_id="ragi",
        state="KARNATAKA",
        season="kharif",
        weather_features=_sample_weather(),
        soil_features=_sample_soil(),
        reference_year=2014,
    )
    assert pred.status == "unavailable"
    assert "version_mismatch" in pred.reason

    # Also verify numpy mismatch refuses to load
    bad_meta_np = json.loads(DEFAULT_META_PATH.read_text(encoding="utf-8"))
    bad_meta_np["numpy_version"] = "0.0.1-mismatch"
    meta_np = tmp_path / "season_risk_meta_np.json"
    meta_np.write_text(json.dumps(bad_meta_np), encoding="utf-8")
    svc_np = SeasonRiskService(model_path=DEFAULT_MODEL_PATH, meta_path=meta_np)
    assert svc_np.load(force=True) is False
    assert "numpy_version" in svc_np.load_error


def test_predict_ok_returns_uncertainty_and_drivers() -> None:
    svc = SeasonRiskService()
    soil = extract_soil_features_for_point(12.97, 77.59) or _sample_soil()
    pred = svc.predict(
        crop_id="ragi",
        state="KARNATAKA",
        season="kharif",
        weather_features=_sample_weather(),
        soil_features=soil,
        reference_year=2014,
    )
    assert pred.status == "ok"
    assert pred.probability_below_normal is not None
    assert 0.0 <= pred.probability_below_normal <= 1.0
    assert pred.uncertainty_low is not None and pred.uncertainty_high is not None
    assert pred.uncertainty_low <= pred.probability_below_normal <= pred.uncertainty_high
    assert pred.risk_level in {"low", "moderate", "high"}
    assert len(pred.drivers) == 3
    assert all(d.direction in {"increases_risk", "decreases_risk"} for d in pred.drivers)
    # Current model did not beat both baselines -> display_only must stay True
    assert pred.beats_baselines_both_validations is svc.beats_baselines_both
    if not svc.beats_baselines_both:
        assert pred.display_only is True
        assert compute_season_risk_adjustment(pred, service=svc) == 0.0


@pytest.mark.parametrize(
    ("kwargs", "expected_reason"),
    [
        (
            {
                "crop_id": "ragi",
                "state": "KERALA",
                "season": "kharif",
                "weather_features": _sample_weather(),
                "soil_features": _sample_soil(),
                "reference_year": 2014,
            },
            "outside_trained_states",
        ),
        (
            {
                "crop_id": "wheat",
                "state": "KARNATAKA",
                "season": "kharif",
                "weather_features": _sample_weather(),
                "soil_features": _sample_soil(),
                "reference_year": 2014,
            },
            "outside_trained_crops",
        ),
        (
            {
                "crop_id": "ragi",
                "state": "KARNATAKA",
                "season": "kharif",
                "weather_features": _sample_weather(),
                "soil_features": _sample_soil(),
                "reference_year": 1985,
            },
            "outside_trained_years",
        ),
        (
            {
                "crop_id": "ragi",
                "state": "KARNATAKA",
                "season": "kharif",
                "weather_features": None,
                "soil_features": _sample_soil(),
                "reference_year": 2014,
            },
            "missing_weather_features",
        ),
        (
            {
                "crop_id": "ragi",
                "state": "KARNATAKA",
                "season": "kharif",
                "weather_features": _sample_weather(),
                "soil_features": None,
                "reference_year": 2014,
            },
            "missing_soil_features",
        ),
    ],
)
def test_abstention_conditions(kwargs: dict[str, object], expected_reason: str) -> None:
    svc = SeasonRiskService()
    pred = svc.predict(**kwargs)  # type: ignore[arg-type]
    assert pred.status == "abstained"
    assert pred.reason == expected_reason
    assert pred.probability_below_normal is None


def test_cv_splits_have_zero_future_or_district_group_leakage() -> None:
    if not DATASET_PATH.is_file():
        pytest.skip("ml/data/season_risk_dataset.csv.gz not present")
    if str(ML_DIR) not in sys.path:
        sys.path.insert(0, str(ML_DIR))
    import train_season_risk as tr

    raw_df = pd.read_csv(DATASET_PATH)
    counts = raw_df.groupby(["district_key", "crop_id", "season"])["year"].transform("count")
    df = raw_df.loc[counts >= tr.MIN_SERIES_YEARS].copy().reset_index(drop=True)

    # 1. Causal expanding-window audit: strictly train year < val year
    causal = tr.build_causal_splits(df, start_val_year=2008)
    assert len(causal) > 0
    for label, tr_idx, va_idx in causal:
        assert int(df.iloc[tr_idx]["year"].max()) < int(df.iloc[va_idx]["year"].min()), label

    # 2. LDGO: zero parent district_group overlap between train and val
    ldgo = tr.build_ldgo_splits(df, n_splits=5)
    assert len(ldgo) >= 2
    for label, tr_idx, va_idx in ldgo:
        tr_groups = set(df.iloc[tr_idx]["district_group"].unique())
        va_groups = set(df.iloc[va_idx]["district_group"].unique())
        assert tr_groups.isdisjoint(va_groups), label

    # 3. LOYO: held-out year never appears in training fold
    loyo = tr.build_loyo_splits(df)
    assert len(loyo) >= 5
    for label, tr_idx, va_idx in loyo:
        tr_years = set(df.iloc[tr_idx]["year"].unique())
        va_years = set(df.iloc[va_idx]["year"].unique())
        assert tr_years.isdisjoint(va_years), label


def test_reproducibility_with_fixed_seed() -> None:
    if str(ML_DIR) not in sys.path:
        sys.path.insert(0, str(ML_DIR))
    import train_season_risk as tr

    m1_reg, m1_clf = tr._make_models(seed=42)["hist_gradient_boosting"]
    m2_reg, m2_clf = tr._make_models(seed=42)["hist_gradient_boosting"]
    assert m1_clf.named_steps["est"].random_state == 42
    assert m2_clf.named_steps["est"].random_state == 42
    assert m1_reg.named_steps["est"].random_state == 42
    assert m2_reg.named_steps["est"].random_state == 42

    # Runtime repeated calls on identical inputs must match identically
    svc = SeasonRiskService()
    p1 = svc.predict(
        crop_id="cotton",
        state="KARNATAKA",
        season="kharif",
        weather_features=_sample_weather(),
        soil_features=_sample_soil(),
        reference_year=2014,
    )
    p2 = svc.predict(
        crop_id="cotton",
        state="KARNATAKA",
        season="kharif",
        weather_features=_sample_weather(),
        soil_features=_sample_soil(),
        reference_year=2014,
    )
    assert p1.model_dump() == p2.model_dump()


def test_ranking_gate_clamps_and_legacy_kaggle_disabled_for_soil_test() -> None:
    # Legacy Kaggle model MUST remain off for soil-test requests (unit mismatch)
    req = RecommendRequest(
        soil=SoilType.RED,
        season=Season.KHARIF,
        rain="medium",
        water=WaterSource.RAINFED,
        soil_test=SoilTest(ph=6.2, oc=0.6, n_rating="low", p_rating="medium", k_rating="high"),
    )
    resp = recommend_crops(req)
    assert resp.ml_used is False

    # Confirm ranking adjustment stays 0.0 when model does not beat both baselines
    svc = SeasonRiskService()
    pred = svc.predict(
        crop_id="rice",
        state="KARNATAKA",
        season="kharif",
        weather_features=_sample_weather(),
        soil_features=_sample_soil(),
        reference_year=2014,
    )
    if not svc.beats_baselines_both:
        assert compute_season_risk_adjustment(pred, service=svc) == 0.0


def test_dataset_single_source_guard_and_rejects_mixed_sources() -> None:
    if not DATASET_PATH.is_file():
        pytest.skip("ml/data/season_risk_dataset.csv.gz not present")
    if str(ML_DIR) not in sys.path:
        sys.path.insert(0, str(ML_DIR))
    import train_season_risk as tr

    df = pd.read_csv(DATASET_PATH)
    assert "source" in df.columns
    assert tr.assert_single_weather_source(df) == "open_meteo_archive"

    # Reject mixed weather sources (e.g., Open-Meteo + NASA POWER)
    mixed = df.head(4).copy()
    mixed.loc[mixed.index[0], "source"] = "nasa_power"
    with pytest.raises(ValueError, match="Mixed or unexpected weather sources"):
        tr.assert_single_weather_source(mixed)

    # Reject null source
    with_null = df.head(4).copy()
    with_null.loc[with_null.index[0], "source"] = None
    with pytest.raises(ValueError, match="null 'source'"):
        tr.assert_single_weather_source(with_null)

    # Reject missing source column
    no_col = df.head(4).drop(columns=["source"])
    with pytest.raises(ValueError, match="missing required 'source' column"):
        tr.assert_single_weather_source(no_col)


def test_openmeteo_budget_weight_and_priority_order(tmp_path: Path) -> None:
    if str(ML_DIR) not in sys.path:
        sys.path.insert(0, str(ML_DIR))
    import build_season_risk_dataset as b

    # Official formula: locations * max(1, (vars*models)/10) * max(1, days/14)
    assert b.estimate_openmeteo_call_weight("2015-01-01", "2015-01-14", n_vars=3) == 1
    assert b.estimate_openmeteo_call_weight("1998-01-01", "2015-03-31", n_vars=3) == 450
    assert b.estimate_openmeteo_call_weight("1997-01-01", "2015-12-31", n_vars=3) > (
        b.estimate_openmeteo_call_weight("2005-01-01", "2014-12-31", n_vars=3)
    )

    tracker = b.OpenMeteoBudgetTracker(path=tmp_path / "budget.json")
    wait_s, win = tracker.wait_seconds_for(500)
    assert wait_s == 0.0 and win == ""
    tracker.record(500)
    wait_s, win = tracker.wait_seconds_for(200)
    assert wait_s > 0.0 and win == "minute"

    # Priority order: Karnataka must come strictly first in ingestion_status.json
    status_path = ML_DIR / "data" / "ingestion_status.json"
    if status_path.is_file():
        doc = json.loads(status_path.read_text(encoding="utf-8"))
        keys = list(doc["districts"].keys())
        assert keys[0].startswith("KARNATAKA|")
        ka_indices = [i for i, k in enumerate(keys) if k.startswith("KARNATAKA|")]
        non_ka_indices = [i for i, k in enumerate(keys) if not k.startswith("KARNATAKA|")]
        assert max(ka_indices) < min(non_ka_indices)
