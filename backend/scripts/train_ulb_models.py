"""Train and calibrate native ULB models.

The ULB schema is:
    Time, V1..V28, Amount, Class

The raw models are saved as rf_ulb.pkl, xgb_ulb.pkl and lgbm_ulb.pkl.
Platt-calibrated wrappers are saved as <name>_ulb_calibrated.pkl.
"""

from __future__ import annotations

import sys
from pathlib import Path

import joblib
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from calibration import calibrate_platt  # noqa: E402


MODEL_DIR = BACKEND_DIR / "models"
DATASET_CANDIDATES = [
    BACKEND_DIR / "data" / "creditcard.csv",
    BACKEND_DIR / "backend" / "data" / "creditcard.csv",
]
ULB_FEATURES = ["Time", *[f"V{i}" for i in range(1, 29)], "Amount"]


def find_creditcard_path():
    for candidate in DATASET_CANDIDATES:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        "creditcard.csv introuvable. Chemins attendus : "
        + ", ".join(str(candidate) for candidate in DATASET_CANDIDATES)
    )


def save_model(model, filename):
    destination = MODEL_DIR / filename
    joblib.dump(model, destination)
    print(f"Model saved: {destination}")
    return destination


def train_ulb_models():
    dataset_path = find_creditcard_path()
    data = pd.read_csv(dataset_path)

    missing_columns = [
        column for column in ULB_FEATURES + ["Class"] if column not in data
    ]
    if missing_columns:
        raise ValueError(f"Colonnes ULB manquantes : {missing_columns}")

    X = data[ULB_FEATURES]
    y = data["Class"].astype(int)

    X_train, X_calibration, y_train, y_calibration = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    fraud_count = int(y_train.sum())
    legitimate_count = len(y_train) - fraud_count
    scale_pos_weight = legitimate_count / fraud_count if fraud_count else 1

    print(
        f"Train: {len(X_train)} rows, {fraud_count} frauds; "
        f"calibration: {len(X_calibration)} rows"
    )

    models = {
        "rf": RandomForestClassifier(
            n_estimators=120,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        ),
        "xgb": XGBClassifier(
            n_estimators=160,
            max_depth=6,
            scale_pos_weight=scale_pos_weight,
            random_state=42,
            tree_method="hist",
            eval_metric="logloss",
        ),
        "lgbm": LGBMClassifier(
            n_estimators=160,
            class_weight="balanced",
            random_state=42,
        ),
    }

    for model_name, model in models.items():
        print(f"\nTraining {model_name}...")
        model.fit(X_train, y_train)
        save_model(model, f"{model_name}_ulb.pkl")

        calibration_probabilities = model.predict_proba(X_calibration)[:, 1]
        print(
            f"{model_name}: "
            f"AUC {roc_auc_score(y_calibration, calibration_probabilities):.4f}, "
            f"Brier {brier_score_loss(y_calibration, calibration_probabilities):.6f}"
        )

        calibrator = calibrate_platt(model, X_calibration, y_calibration)
        save_model(
            calibrator,
            f"{model_name}_ulb_calibrated.pkl",
        )

        calibrated_probabilities = calibrator.predict_proba(
            X_calibration
        )[:, 1]
        print(
            f"{model_name} calibrated: "
            f"Brier {brier_score_loss(y_calibration, calibrated_probabilities):.6f}"
        )

    print("\nULB models and calibrated wrappers are ready.")


if __name__ == "__main__":
    train_ulb_models()
