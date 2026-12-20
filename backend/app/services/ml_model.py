"""ML model loader with strict scikit-learn version verification."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import DATA_DIR
from app.schemas import SoilCardInput

DEFAULT_MODEL_PATH = DATA_DIR / "model.joblib"
DEFAULT_META_PATH = DATA_DIR / "model_meta.json"


@dataclass
class ModelStatus:
    loaded: bool
    reason: str
    installed_sklearn: str
    expected_sklearn: str | None = None
    covered_crops: list[str] | None = None
    feature_names: list[str] | None = None
    model: Any = None


def load_ml_model(
    model_path: Path = DEFAULT_MODEL_PATH,
    meta_path: Path = DEFAULT_META_PATH,
) -> ModelStatus:
    """Load joblib model only if model_meta.json matches installed sklearn version."""
    import joblib
    import sklearn

    installed = sklearn.__version__
    if not meta_path.is_file() or not model_path.is_file():
        return ModelStatus(
            loaded=False,
            reason="model artifact or model_meta.json not found",
            installed_sklearn=installed,
        )

    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return ModelStatus(
            loaded=False,
            reason=f"failed to read model_meta.json: {exc}",
            installed_sklearn=installed,
        )

    expected = meta.get("sklearn_version")
    if expected != installed:
        return ModelStatus(
            loaded=False,
            reason=f"sklearn version mismatch: expected {expected}, installed {installed}",
            installed_sklearn=installed,
            expected_sklearn=expected,
        )

    try:
        model = joblib.load(model_path)
    except Exception as exc:  # noqa: BLE001
        return ModelStatus(
            loaded=False,
            reason=f"failed to load model.joblib: {exc}",
            installed_sklearn=installed,
            expected_sklearn=expected,
        )

    classes = [str(c) for c in meta.get("classes", [])]
    feature_names = [str(f) for f in meta.get("feature_names", ["N", "P", "K", "ph"])]
    return ModelStatus(
        loaded=True,
        reason="ok",
        installed_sklearn=installed,
        expected_sklearn=expected,
        covered_crops=classes,
        feature_names=feature_names,
        model=model,
    )


def compute_ml_adjustments(
    soil_card: SoilCardInput,
    status: ModelStatus,
    max_adjustment: float = 10.0,
) -> tuple[dict[str, float], bool]:
    """Compute bounded [-max_adjustment, +max_adjustment] score deltas for covered crops."""
    if not status.loaded or status.model is None or not status.covered_crops:
        return {}, False

    feature_names = status.feature_names or ["N", "P", "K", "ph"]
    values_map = {
        "N": float(soil_card.n),
        "P": float(soil_card.p),
        "K": float(soil_card.k),
        "ph": float(soil_card.ph),
    }
    row = {feat: values_map[feat] for feat in feature_names if feat in values_map}
    if len(row) != len(feature_names):
        return {}, False

    import pandas as pd

    frame = pd.DataFrame([row], columns=feature_names)
    probs = status.model.predict_proba(frame)[0]
    model_classes = [str(c) for c in status.model.classes_]
    baseline = 1.0 / max(len(model_classes), 1)

    adjustments: dict[str, float] = {}
    for crop_id, prob in zip(model_classes, probs, strict=True):
        # Scale probability deviation from uniform prior into [-max_adjustment, +max_adjustment]
        raw_delta = ((float(prob) - baseline) / max(1.0 - baseline, 1e-6)) * max_adjustment * 2.0
        clamped = max(-max_adjustment, min(max_adjustment, raw_delta))
        adjustments[crop_id] = round(clamped, 2)

    return adjustments, True
