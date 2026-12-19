"""Unit tests for Soil Health Card and Soil Test Integration."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.schemas import RecommendRequest, SoilTest
from app.services.rules import (
    count_soil_test_subfactors,
    derive_nutrient_ratings,
    evaluate_crop_soil_test,
    load_rule_assets,
    recommend_crops,
)

THRESHOLDS_PATH = Path(__file__).resolve().parent.parent / "app" / "data" / "soil_test_thresholds.json"


def test_thresholds_file_validity() -> None:
    data = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
    assert data["verification"] == "TODO-VERIFY"
    assert "https://soilhealth.dac.gov.in/" in data["source_url"]
    assert data["ph"]["neutral_min"] == 6.5
    assert data["ph"]["neutral_max"] == 7.5
    assert data["primary_nutrients"]["n"]["low_max"] == 280.0
    assert data["primary_nutrients"]["p"]["low_max"] == 23.0
    assert data["primary_nutrients"]["k"]["low_max"] == 140.0


def test_derive_nutrient_ratings() -> None:
    thresholds = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))

    # Numeric derivation
    st1 = SoilTest(n=200.0, p=35.0, k=300.0)
    ratings1 = derive_nutrient_ratings(st1, thresholds)
    assert ratings1 == {"n": "low", "p": "medium", "k": "high"}

    # Explicit chip overrides numeric
    st2 = SoilTest(n=200.0, n_rating="high", p=80.0, p_rating="low", k=100.0)
    ratings2 = derive_nutrient_ratings(st2, thresholds)
    assert ratings2["n"] == "high"
    assert ratings2["p"] == "low"
    assert ratings2["k"] == "low"

    # Missing values
    st3 = SoilTest(ph=7.0)
    ratings3 = derive_nutrient_ratings(st3, thresholds)
    assert ratings3 == {"n": None, "p": None, "k": None}


def test_count_soil_test_subfactors() -> None:
    assert count_soil_test_subfactors(None) == 0
    assert count_soil_test_subfactors(SoilTest()) == 0
    assert count_soil_test_subfactors(SoilTest(ph=6.5)) == 1
    assert count_soil_test_subfactors(SoilTest(ph=6.5, ec=1.2)) == 2
    assert count_soil_test_subfactors(SoilTest(ph=6.5, n_rating="low")) == 2
    assert count_soil_test_subfactors(SoilTest(n=200.0, p=30.0, k_rating="high")) == 3
    assert count_soil_test_subfactors(SoilTest(ph=7.0, ec=0.8, n=250.0, p=30.0, k=200.0)) == 5


def test_evaluate_crop_soil_test_ph_ec_nutrients() -> None:
    assets = load_rule_assets()
    rice = next(c for c in assets.crops if c["id"] == "rice")
    cotton = next(c for c in assets.crops if c["id"] == "cotton")

    # Rice prefers acidic/mildly acidic pH 5.0 - 6.5
    st_acidic = SoilTest(ph=5.5, ec=1.0, n_rating="high", p_rating="medium", k_rating="medium")
    score, tier, keys, texts = evaluate_crop_soil_test(
        rice, st_acidic, assets.thresholds or {}, assets.reasons, locale="en"
    )
    assert score == 1.0
    assert tier == "best"
    assert "ph_optimal" in keys
    assert "salinity_ok" in keys
    assert "nutrient_demand_met" in keys

    # Alkaline soil pH 8.2 penalizes Rice (pH max is 6.5)
    st_alkaline = SoilTest(ph=8.2, ec=1.0)
    score_alk, tier_alk, keys_alk, texts_alk = evaluate_crop_soil_test(
        rice, st_alkaline, assets.thresholds or {}, assets.reasons, locale="en"
    )
    assert score_alk < 0.6
    assert "ph_high" in keys_alk
    assert any("above" in t for t in texts_alk)

    # Cotton has salinity tolerance EC max 3.5; EC 4.5 should penalize
    st_salty = SoilTest(ph=7.5, ec=4.8)
    score_salt, _, keys_salt, texts_salt = evaluate_crop_soil_test(
        cotton, st_salty, assets.thresholds or {}, assets.reasons, locale="en"
    )
    assert "salinity_high" in keys_salt
    assert any("exceeds" in t for t in texts_salt)


def test_multilingual_reasons() -> None:
    assets = load_rule_assets()
    rice = next(c for c in assets.crops if c["id"] == "rice")
    st = SoilTest(ph=5.2, ec=1.0)

    for loc in ("en", "kn", "hi", "te", "ta"):
        _, _, _, texts = evaluate_crop_soil_test(
            rice, st, assets.thresholds or {}, assets.reasons, locale=loc
        )
        assert len(texts) >= 2
        assert all(len(t) > 0 for t in texts)


def test_weight_switching_and_soil_test_effect() -> None:
    cfg = Settings()
    # Baseline without soil test
    req_no_test = RecommendRequest(
        soil="black", season="kharif", rain="medium", water="borewell", locale="en"
    )
    resp_no_test = recommend_crops(req_no_test, settings=cfg)
    assert resp_no_test.soil_test_effect is None
    for rec in resp_no_test.recommendations:
        factor_names = [f.factor for f in rec.breakdown.factors]
        assert "soil_test" not in factor_names
        # Weights should sum to 100
        assert sum(f.weight_pct for f in rec.breakdown.factors) == 100

    # Soil test with < 2 sub-factors should NOT switch weights
    req_single = RecommendRequest(
        soil="black",
        season="kharif",
        rain="medium",
        water="borewell",
        locale="en",
        soil_test=SoilTest(ph=6.5),
    )
    resp_single = recommend_crops(req_single, settings=cfg)
    assert resp_single.soil_test_effect is None

    # Soil test with >= 2 sub-factors switches weights and returns soil_test_effect
    req_with_test = RecommendRequest(
        soil="black",
        season="kharif",
        rain="medium",
        water="borewell",
        locale="en",
        soil_test=SoilTest(ph=5.2, ec=1.0, n_rating="low", p_rating="low", k_rating="low"),
    )
    resp_with_test = recommend_crops(req_with_test, settings=cfg)
    assert resp_with_test.soil_test_effect is not None
    assert len(resp_with_test.soil_test_effect) >= 3

    # Check breakdown factors contain soil_test with 30% weight
    for rec in resp_with_test.recommendations:
        factor_map = {f.factor: f for f in rec.breakdown.factors}
        assert "soil_test" in factor_map
        assert factor_map["soil_test"].weight_pct == 30
        assert factor_map["soil"].weight_pct == 20
        assert factor_map["season"].weight_pct == 25
        assert factor_map["rain"].weight_pct == 15
        assert factor_map["water"].weight_pct == 10
        assert sum(f.weight_pct for f in rec.breakdown.factors) == 100

    # Source info contains Soil Health Card guidelines
    source_names = [s.name for s in resp_with_test.sources]
    assert "soil_health_card:guidelines" in source_names


def test_ml_used_is_false_when_soil_test_present() -> None:
    # Even if soil_card is present, soil_test presence forces ml_used=False
    req = RecommendRequest(
        soil="black",
        season="kharif",
        rain="medium",
        water="borewell",
        locale="en",
        soil_card={"n": 80, "p": 45, "k": 40, "ph": 6.5},
        soil_test=SoilTest(ph=6.5, ec=1.0),
    )
    resp = recommend_crops(req)
    assert resp.ml_used is False
    for rec in resp.recommendations:
        assert rec.breakdown.ml_delta == 0.0


def test_schema_range_validation() -> None:
    # Valid ranges pass
    valid = SoilTest(ph=3.5, ec=0.0, oc=0.1, n=50.0, p=10.0, k=50.0)
    assert valid.ph == 3.5

    # Out of range throws ValidationError
    with pytest.raises(ValidationError):
        SoilTest(ph=2.0)  # ge=3.0

    with pytest.raises(ValidationError):
        SoilTest(ph=12.0)  # le=11.0

    with pytest.raises(ValidationError):
        SoilTest(ec=-0.5)  # ge=0.0

    with pytest.raises(ValidationError):
        SoilTest(n=1500.0)  # le=1000.0


def test_saved_field_persists_soil_test(tmp_path: Path) -> None:
    from app.schemas import SavedFieldCreate
    from app.services.storage import SQLiteStorageAdapter

    db_file = tmp_path / "test_fields.db"
    cfg = Settings(DB_PATH=str(db_file))
    adapter = SQLiteStorageAdapter(cfg)
    payload = SavedFieldCreate(
        anonymous_id="anon_test_123456",
        field_label="South Red Plot",
        soil="red",
        season="kharif",
        rain="medium",
        water="rainfed",
        crop_id="ragi",
        soil_test=SoilTest(ph=5.6, ec=0.8, n_rating="low", p_rating="medium"),
    )
    saved = adapter.save_field(payload)
    assert saved.soil_test is not None
    assert saved.soil_test.ph == 5.6
    assert saved.soil_test.n_rating == "low"

    listed = adapter.list_fields("anon_test_123456")
    assert len(listed) == 1
    assert listed[0].soil_test is not None
    assert listed[0].soil_test.ph == 5.6
    assert listed[0].soil_test.p_rating == "medium"


def test_soil_test_ratings_change_ranking_and_effect_matches() -> None:
    cfg = Settings()
    base_req = RecommendRequest(
        soil="black",
        season="kharif",
        rain="medium",
        water="borewell",
        locale="en",
    )
    acidic_low = RecommendRequest(
        soil="black",
        season="kharif",
        rain="medium",
        water="borewell",
        locale="en",
        soil_test=SoilTest(ph=5.2, ec=0.8, n_rating="high", p_rating="high", k_rating="medium"),
    )
    alkaline_poor = RecommendRequest(
        soil="black",
        season="kharif",
        rain="medium",
        water="borewell",
        locale="en",
        soil_test=SoilTest(ph=8.3, ec=2.8, n_rating="low", p_rating="low", k_rating="low"),
    )

    resp_base = recommend_crops(base_req, settings=cfg)
    resp_acidic = recommend_crops(acidic_low, settings=cfg)
    resp_alk = recommend_crops(alkaline_poor, settings=cfg)

    assert resp_acidic.ml_used is False
    assert resp_alk.ml_used is False

    acidic_scores = {r.name: r.breakdown.final_score for r in resp_acidic.recommendations}
    alk_scores = {r.name: r.breakdown.final_score for r in resp_alk.recommendations}
    assert acidic_scores != alk_scores

    # Verify soil_test_effect matches exact score delta & rank ordering against baseline
    base_rank = {r.name: idx + 1 for idx, r in enumerate(resp_base.recommendations)}
    base_bucket = {r.name: r.score for r in resp_base.recommendations}
    acidic_rank = {r.name: idx + 1 for idx, r in enumerate(resp_acidic.recommendations)}
    acidic_bucket = {r.name: r.score for r in resp_acidic.recommendations}

    assert resp_acidic.soil_test_effect is not None
    assert any(eff.original_rank != eff.new_rank for eff in resp_acidic.soil_test_effect)
    for eff in resp_acidic.soil_test_effect:
        if eff.crop_name in base_rank:
            assert eff.original_rank == base_rank[eff.crop_name]
            assert eff.original_score == base_bucket[eff.crop_name]
        else:
            assert eff.original_rank > len(base_rank)
        if eff.crop_name in acidic_rank:
            assert eff.new_rank == acidic_rank[eff.crop_name]
            assert eff.new_score == acidic_bucket[eff.crop_name]
        else:
            assert eff.new_rank > len(acidic_rank)
        assert eff.score_delta == pytest.approx(eff.new_rule_score - eff.original_rule_score, abs=0.15)
