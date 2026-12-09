"""Unit tests for ML bounded adjustments, coverage, and sklearn version safety."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import sklearn

from app.config import REPO_ROOT
from app.schemas import RecommendRequest, SoilCardInput
from app.services.ml_model import ModelStatus, compute_ml_adjustments, load_ml_model
from app.services.rules import recommend_crops


def test_ml_adjustment_clamped_and_covered_only() -> None:
    fake_model = MagicMock()
    fake_model.classes_ = np.array(["cotton", "maize", "rice", "tur"])
    # Extreme probability 1.0 for rice, 0.0 for others
    fake_model.predict_proba.return_value = np.array([[0.0, 0.0, 1.0, 0.0]])

    status = ModelStatus(
        loaded=True,
        reason="ok",
        installed_sklearn=sklearn.__version__,
        expected_sklearn=sklearn.__version__,
        covered_crops=["cotton", "maize", "rice", "tur"],
        feature_names=["N", "P", "K", "ph"],
        model=fake_model,
    )
    adjustments, used = compute_ml_adjustments(
        SoilCardInput(n=90, p=45, k=40, ph=6.5),
        status,
        max_adjustment=10.0,
    )
    assert used is True
    assert adjustments["rice"] == 10.0
    assert adjustments["cotton"] >= -10.0
    for val in adjustments.values():
        assert -10.0 <= val <= 10.0
    # Uncovered crops must not appear
    assert "ragi" not in adjustments
    assert "jowar" not in adjustments


def test_ml_never_overrides_season_filter() -> None:
    fake_model = MagicMock()
    fake_model.classes_ = np.array(["cotton", "maize", "rice", "tur"])
    fake_model.predict_proba.return_value = np.array([[0.99, 0.01, 0.0, 0.0]])

    status = ModelStatus(
        loaded=True,
        reason="ok",
        installed_sklearn=sklearn.__version__,
        expected_sklearn=sklearn.__version__,
        covered_crops=["cotton", "maize", "rice", "tur"],
        feature_names=["N", "P", "K", "ph"],
        model=fake_model,
    )
    req = RecommendRequest(
        soil="black",
        season="rabi",
        rain="medium",
        water="borewell",
        soil_card=SoilCardInput(n=120, p=45, k=20, ph=7.0),
    )
    resp = recommend_crops(req, model_status=status)
    assert resp.ml_used is True
    assert "Cotton" not in {c.name for c in resp.recommendations}
    assert "cotton" in {e.crop for e in resp.excluded}


def test_sklearn_version_mismatch_refuses_to_load(tmp_path: Path) -> None:
    model_path = tmp_path / "model.joblib"
    meta_path = tmp_path / "model_meta.json"
    model_path.write_bytes(b"not-loaded")
    meta_path.write_text(json.dumps({"sklearn_version": "0.0.0-mismatch"}), encoding="utf-8")

    status = load_ml_model(model_path=model_path, meta_path=meta_path)
    assert status.loaded is False
    assert "mismatch" in status.reason

    # Rules continue working cleanly even when ML refuses to load
    req = RecommendRequest(
        soil="black",
        season="kharif",
        rain="medium",
        water="rainfed",
        soil_card=SoilCardInput(n=40, p=40, k=40, ph=6.5),
    )
    resp = recommend_crops(req, model_status=status)
    assert resp.ml_used is False
    assert len(resp.recommendations) == 3


def test_trained_artifacts_match_installed_sklearn() -> None:
    coverage_path = REPO_ROOT / "ml" / "coverage.json"
    assert coverage_path.is_file()
    coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
    assert coverage["covered_crops"] == ["cotton", "maize", "rice", "tur"]

    status = load_ml_model()
    assert status.loaded is True, status.reason
    assert status.expected_sklearn == sklearn.__version__


def test_train_missing_csv_stops_with_message(tmp_path: Path, capsys) -> None:
    import sys

    ml_dir = REPO_ROOT / "ml"
    if str(ml_dir) not in sys.path:
        sys.path.insert(0, str(ml_dir))
    import train

    rc = train.main(csv_path=tmp_path / "missing_Crop_recommendation.csv")
    captured = capsys.readouterr()
    assert rc == 1
    assert "Missing dataset" in captured.err
