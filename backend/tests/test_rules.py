"""Unit tests for deterministic rule scoring, exclusions, fit mapping, and golden cases."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.config import Settings
from app.schemas import RecommendRequest
from app.services.rules import (
    compute_rule_score,
    load_rule_assets,
    map_fit_score,
    recommend_crops,
    score_factor,
)

GOLDEN_PATH = Path(__file__).resolve().parent / "golden.json"


def test_score_factor_best_ok_mismatch() -> None:
    spec = {"best": ["black"], "ok": ["red"]}
    assert score_factor("black", spec) == (1.0, "best")
    assert score_factor("red", spec) == (0.5, "ok")
    assert score_factor("sandy", spec) == (0.0, "mismatch")


def test_compute_rule_score_weights() -> None:
    settings = Settings()
    crop = {
        "soil": {"best": ["black"], "ok": ["red"]},
        "season": {"best": ["kharif"], "ok": ["rabi"]},
        "rain": {"best": ["medium"], "ok": ["low"]},
        "water": {"best": ["rainfed"], "ok": ["tank"]},
    }
    # All best -> 100
    score_all, _ = compute_rule_score(crop, "black", "kharif", "medium", "rainfed", settings)
    assert score_all == pytest.approx(100.0)

    # Single factor ok: soil ok (0.5 * 35 = 17.5 loss -> 82.5)
    score_soil_ok, _ = compute_rule_score(crop, "red", "kharif", "medium", "rainfed", settings)
    assert score_soil_ok == pytest.approx(82.5)

    # Season ok (0.5 * 30 = 15 loss -> 85.0)
    score_season_ok, _ = compute_rule_score(crop, "black", "rabi", "medium", "rainfed", settings)
    assert score_season_ok == pytest.approx(85.0)

    # Rain mismatch (0 * 20 = 20 loss -> 80.0)
    score_rain_bad, _ = compute_rule_score(crop, "black", "kharif", "high", "rainfed", settings)
    assert score_rain_bad == pytest.approx(80.0)

    # Water mismatch (0 * 15 = 15 loss -> 85.0)
    score_water_bad, _ = compute_rule_score(crop, "black", "kharif", "medium", "drip", settings)
    assert score_water_bad == pytest.approx(85.0)


@pytest.mark.parametrize(
    ("score", "expected_fit"),
    [
        (100.0, 5),
        (90.0, 5),
        (89.99, 4),
        (75.0, 4),
        (74.99, 3),
        (60.0, 3),
        (59.99, 2),
        (40.0, 2),
        (39.99, 1),
        (0.0, 1),
    ],
)
def test_fit_mapping_boundaries(score: float, expected_fit: int) -> None:
    assert map_fit_score(score) == expected_fit


def test_season_hard_exclusion() -> None:
    req = RecommendRequest(soil="black", season="rabi", rain="medium", water="borewell")
    resp = recommend_crops(req)
    rec_names = {c.name.lower() for c in resp.recommendations}
    excluded_map = {e.crop: e for e in resp.excluded}

    assert "tur" not in rec_names
    assert "cotton" not in rec_names
    assert excluded_map["tur"].reason_code == "season_mismatch"
    assert excluded_map["cotton"].reason_code == "season_mismatch"
    assert "Rabi" in excluded_map["tur"].reason


def test_crops_json_marked_todo_verify_with_sources() -> None:
    assets = load_rule_assets()
    assert len(assets.crops) == 8
    for crop in assets.crops:
        assert crop["verification"] == "TODO-VERIFY"
        assert "TODO-VERIFY" in crop["source"]
        assert crop["water_need_verification"] == "TODO-VERIFY"
        assert crop["water_need_source"]
        assert crop["risk_verification"] == "TODO-VERIFY"
        assert crop["risk_source"]
        for key in ("soil", "season", "rain", "water", "duration_days", "cautions"):
            assert crop[key]["verification"] == "TODO-VERIFY"
            assert crop[key]["source"]


def test_crops_user_csv_overrides_default_json(tmp_path: Path) -> None:
    csv_path = tmp_path / "crops_user.csv"
    csv_path.write_text(
        "id,name,name_en,name_kn,name_hi,tone,soil_best,soil_ok,season_best,season_ok,"
        "rain_best,rain_ok,water_best,water_ok,sowing_start,sowing_end,duration_min,duration_max,"
        "water_need,risk,verification,source\n"
        "millet,Millet,Millet,ನವಣೆ,कंगनी,crop-ragi,red,black,kharif,,low,medium,rainfed,drip,"
        "5,6,90,100,Low,Low,VERIFIED,UAS-Bangalore\n",
        encoding="utf-8",
    )
    assets = load_rule_assets(user_csv_path=csv_path)
    assert assets.rules_version == "user-csv"
    assert len(assets.crops) == 1
    assert assets.crops[0]["id"] == "millet"
    assert assets.crops[0]["source"] == "UAS-Bangalore"


def test_golden_cases() -> None:
    cases = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    assert len(cases) == 20
    for case in cases:
        req = RecommendRequest(**case["request"])
        resp = recommend_crops(req)
        expect = case["expect"]

        assert len(resp.recommendations) >= expect["min_recs"], case["id"]
        assert len(resp.recommendations) <= 3, case["id"]
        assert resp.recommendations[0].name in expect["top_in"], (case["id"], resp.recommendations[0].name)

        excluded_ids = {item.crop for item in resp.excluded}
        for must_ex in expect["must_exclude"]:
            assert must_ex in excluded_ids, (case["id"], must_ex)

        assert resp.no_strong_match is expect["no_strong_match"], case["id"]
        assert len(resp.improve) >= 1, case["id"]
