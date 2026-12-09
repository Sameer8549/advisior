# %% [markdown]
# # Advisior ML Training Pipeline
# Trains a compact auxiliary soil-card scorer on `ml/data/Crop_recommendation.csv`
# using only crops present in `backend/app/data/crops.json`.
# Never decides crop ranking alone; backend clamps ML adjustment to [-10, +10].

# %%
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

REPO_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = REPO_ROOT / "ml" / "data" / "Crop_recommendation.csv"
COVERAGE_PATH = REPO_ROOT / "ml" / "coverage.json"
CROPS_JSON_PATH = REPO_ROOT / "backend" / "app" / "data" / "crops.json"
MODEL_PATH = REPO_ROOT / "backend" / "app" / "data" / "model.joblib"
META_PATH = REPO_ROOT / "backend" / "app" / "data" / "model_meta.json"

LABEL_MAP = {
    "pigeonpeas": "tur",
}
FEATURE_NAMES = ["N", "P", "K", "ph"]


# %%
def main(csv_path: Path | None = None) -> int:
    dataset_path = csv_path or CSV_PATH
    if not dataset_path.is_file():
        print(
            f"ERROR: Missing dataset at {dataset_path}. "
            "Place Kaggle Crop_recommendation.csv at ml/data/Crop_recommendation.csv and re-run.",
            file=sys.stderr,
        )
        return 1

    if not CROPS_JSON_PATH.is_file():
        print(f"ERROR: Missing crops catalog at {CROPS_JSON_PATH}.", file=sys.stderr)
        return 1

    crops_data = json.loads(CROPS_JSON_PATH.read_text(encoding="utf-8"))
    app_crop_ids = sorted(str(c["id"]).lower() for c in crops_data.get("crops", []))

    df = pd.read_csv(dataset_path)
    df["mapped_label"] = (
        df["label"].astype(str).str.strip().str.lower().replace(LABEL_MAP)
    )

    filtered = df[df["mapped_label"].isin(app_crop_ids)].copy()
    covered_crops = sorted(filtered["mapped_label"].unique().tolist())
    uncovered_crops = sorted(c for c in app_crop_ids if c not in covered_crops)

    coverage = {
        "dataset": (
            str(dataset_path.relative_to(REPO_ROOT).as_posix())
            if dataset_path.is_relative_to(REPO_ROOT)
            else str(dataset_path)
        ),
        "label_map": LABEL_MAP,
        "app_crops": app_crop_ids,
        "covered_crops": covered_crops,
        "uncovered_crops": uncovered_crops,
        "total_dataset_rows": len(df),
        "filtered_rows": len(filtered),
        "class_counts": {
            str(k): int(v)
            for k, v in filtered["mapped_label"].value_counts().sort_index().items()
        },
    }
    COVERAGE_PATH.write_text(json.dumps(coverage, indent=2), encoding="utf-8")
    print("Saved coverage:", json.dumps(coverage, indent=2))

    X = filtered[FEATURE_NAMES].astype(float)
    y = filtered["mapped_label"].astype(str)

    # %%
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y,
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    models = {
        "random_forest": RandomForestClassifier(
            n_estimators=80,
            max_depth=10,
            random_state=42,
            n_jobs=1,
        ),
        "decision_tree": DecisionTreeClassifier(
            max_depth=10,
            random_state=42,
        ),
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, random_state=42)),
            ]
        ),
    }

    metrics_summary: dict[str, dict] = {}
    for name, clf in models.items():
        cv_scores = cross_val_score(clf, X_train, y_train, cv=cv, scoring="accuracy")
        clf.fit(X_train, y_train)
        preds = clf.predict(X_test)
        test_acc = float(accuracy_score(y_test, preds))
        report_dict = classification_report(
            y_test, preds, output_dict=True, zero_division=0
        )
        cm = confusion_matrix(y_test, preds, labels=covered_crops)

        print(f"\n=== {name} ===")
        print(f"5-fold CV accuracy: {cv_scores.mean():.4f} +/- {cv_scores.std():.4f}")
        print(f"Test accuracy (20% holdout): {test_acc:.4f}")
        print(classification_report(y_test, preds, zero_division=0))
        print("Confusion matrix (labels =", covered_crops, "):")
        print(cm)

        metrics_summary[name] = {
            "cv_mean_accuracy": round(float(cv_scores.mean()), 4),
            "cv_std_accuracy": round(float(cv_scores.std()), 4),
            "test_accuracy": round(test_acc, 4),
            "per_class": {
                cls: {
                    "precision": round(float(report_dict[cls]["precision"]), 4),
                    "recall": round(float(report_dict[cls]["recall"]), 4),
                    "f1": round(float(report_dict[cls]["f1-score"]), 4),
                }
                for cls in covered_crops
                if cls in report_dict
            },
            "confusion_matrix": cm.tolist(),
        }

    # %%
    rf = models["random_forest"]
    importances = {
        feat: round(float(imp), 4)
        for feat, imp in zip(FEATURE_NAMES, rf.feature_importances_, strict=True)
    }
    print("\nRandom Forest feature importances:", json.dumps(importances, indent=2))

    warning_msg = (
        "WARNING: Crop_recommendation.csv is a clean, synthetic-like benchmark dataset. "
        "High offline test accuracy does NOT prove real-world Indian field accuracy; "
        "deterministic agronomy rules remain primary and ML is capped at [-10, +10]."
    )
    print("\n" + warning_msg)

    # Refit final compact RandomForest on filtered train/all? Keep holdout-verified rf or fit on X?
    # Fitting on full covered data preserves holdout evaluation while maximizing coverage for inference.
    rf.fit(X, y)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(rf, MODEL_PATH, compress=3)

    meta = {
        "model_type": "RandomForestClassifier",
        "n_estimators": 80,
        "sklearn_version": sklearn.__version__,
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "joblib_version": joblib.__version__,
        "feature_names": FEATURE_NAMES,
        "classes": [str(c) for c in rf.classes_],
        "covered_crops": covered_crops,
        "uncovered_crops": uncovered_crops,
        "feature_importances": importances,
        "metrics": metrics_summary,
        "warning": warning_msg,
    }
    META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"\nSaved model to {MODEL_PATH} ({MODEL_PATH.stat().st_size} bytes)")
    print(f"Saved metadata to {META_PATH}")
    return 0


# %%
if __name__ == "__main__":
    raise SystemExit(main())
