"""Platt scaling calibration for the fraud detection models.

The production models were trained on a synthetic feature set and do not use
the ULB dataset's V1-V28 columns. This module maps the ULB columns onto the
model feature schemas in a deterministic way so that calibration can still be
performed and tested. This mapping is intentionally documented: it does not
turn the ULB dataset into a perfectly representative production dataset.
"""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.model_selection import train_test_split


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = Path(__file__).resolve().parent / "models"

MODEL_PATHS = {
    "random_forest": MODEL_DIR / "optimized_random_forest_model.pkl",
    "xgboost": MODEL_DIR / "xgb_model_optimized.pkl",
}

NORMALIZATION_PATH = MODEL_DIR / "normalization_params.pkl"

DATASET_CANDIDATES = [
    PROJECT_ROOT / "backend" / "data" / "creditcard.csv",
    PROJECT_ROOT / "backend" / "backend" / "data" / "creditcard.csv",
]


def find_creditcard_path():
    for candidate in DATASET_CANDIDATES:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        "creditcard.csv introuvable. Chemins attendus : "
        + ", ".join(str(candidate) for candidate in DATASET_CANDIDATES)
    )


def load_model(model_name):
    if model_name not in MODEL_PATHS:
        raise ValueError(
            f"Modèle inconnu : {model_name}. "
            f"Choisir parmi {sorted(MODEL_PATHS)}"
        )
    return joblib.load(MODEL_PATHS[model_name])


def load_normalization_params():
    amount_mean, amount_std = joblib.load(NORMALIZATION_PATH)
    return float(amount_mean), float(amount_std)


def _model_feature_names(model):
    if hasattr(model, "feature_names_in_"):
        return list(model.feature_names_in_)
    if hasattr(model, "feature_name_"):
        return list(model.feature_name_)
    raise ValueError("Impossible de déterminer les features attendues du modèle")


def build_model_features(creditcard_data, model):
    """Build the features expected by a production model from ULB data."""
    data = creditcard_data.copy()
    if not {"Time", "V1", "Amount"}.issubset(data.columns):
        raise ValueError(
            "Colonnes Time, V1 et Amount requises dans creditcard.csv"
        )

    amount_mean, amount_std = load_normalization_params()

    # ULB has no Origin_ID/Destination_ID. These deterministic proxies keep
    # the feature engineering reproducible without pretending to be real IDs.
    origin_id = (
        (data["Time"].astype(float) * 1000).astype("int64") % 100_000_000
    ) + 1
    destination_id = (
        (data["V1"].fillna(0).abs() * 10_000).astype("int64")
        % 100_000_000
    ) + 1

    amount = data["Amount"].astype(float)
    features = pd.DataFrame(
        {
            "Amount": amount,
            "Transaction_Ratio": amount
            / (origin_id + destination_id + 1),
            "Log_Amount": np.log1p(amount),
            "Origin_Mod_Destination": origin_id * 2 + destination_id,
            "Normalized_Amount": (
                (amount - amount_mean) / amount_std
                if amount_std != 0
                else 0.0
            ),
            "Transaction_Type_Transfer": 1,
            "Transaction_Type_Withdrawal": 0,
        },
        index=data.index,
    )

    expected_features = _model_feature_names(model)
    missing = [
        feature for feature in expected_features if feature not in features
    ]
    if missing:
        raise ValueError(f"Features attendues manquantes : {missing}")

    return features[expected_features]


def calibrate_platt(model, X_calibration, y_calibration):
    calibrator = CalibratedClassifierCV(
        estimator=model,
        method="sigmoid",
        cv="prefit",
    )
    calibrator.fit(X_calibration, y_calibration)
    return calibrator


def evaluate_calibration(y_true, raw_probabilities, calibrated_probabilities):
    return {
        "brier_raw": float(brier_score_loss(y_true, raw_probabilities)),
        "brier_calibrated": float(
            brier_score_loss(y_true, calibrated_probabilities)
        ),
        "log_loss_raw": float(log_loss(y_true, raw_probabilities)),
        "log_loss_calibrated": float(
            log_loss(y_true, calibrated_probabilities)
        ),
    }


def run_calibration(max_rows=None, random_state=42):
    dataset_path = find_creditcard_path()
    data = pd.read_csv(dataset_path)

    if max_rows is not None and len(data) > max_rows:
        fraud_count = int(data["Class"].sum())
        total_count = len(data)
        fraud_sample = max(
            1,
            int(round(max_rows * fraud_count / total_count)),
        )
        legitimate_sample = max_rows - fraud_sample

        fraud_data = data[data["Class"] == 1].sample(
            n=fraud_sample,
            random_state=random_state,
        )
        legitimate_data = data[data["Class"] == 0].sample(
            n=legitimate_sample,
            random_state=random_state,
        )
        data = pd.concat([fraud_data, legitimate_data], ignore_index=True)
        data = data.sample(frac=1, random_state=random_state).reset_index(
            drop=True
        )

    y = data["Class"].astype(int)
    X = data.drop(columns=["Class"])

    # The models are already trained. This split keeps a dedicated calibration
    # fold and an evaluation fold independent from the calibration fold.
    X_train, X_holdout, y_train, y_holdout = train_test_split(
        X,
        y,
        test_size=0.4,
        random_state=random_state,
        stratify=y,
    )
    X_calibration, X_evaluation, y_calibration, y_evaluation = train_test_split(
        X_holdout,
        y_holdout,
        test_size=0.5,
        random_state=random_state,
        stratify=y_holdout,
    )

    results = {
        "dataset_path": str(dataset_path),
        "dataset_rows": len(data),
        "calibration_rows": len(X_calibration),
        "evaluation_rows": len(X_evaluation),
        "evaluation_frauds": int(y_evaluation.sum()),
        "models": {},
    }

    for model_name in sorted(MODEL_PATHS):
        model = load_model(model_name)
        calibration_features = build_model_features(X_calibration, model)
        evaluation_features = build_model_features(X_evaluation, model)

        calibrator = calibrate_platt(
            model,
            calibration_features,
            y_calibration,
        )

        raw_probabilities = model.predict_proba(evaluation_features)[:, 1]
        calibrated_probabilities = calibrator.predict_proba(
            evaluation_features
        )[:, 1]

        metrics = evaluate_calibration(
            y_evaluation,
            raw_probabilities,
            calibrated_probabilities,
        )
        results["models"][model_name] = {
            "calibrator": calibrator,
            "raw_probabilities": raw_probabilities,
            "calibrated_probabilities": calibrated_probabilities,
            **metrics,
        }

    return results


if __name__ == "__main__":
    calibration_results = run_calibration()
    for model_name, model_results in calibration_results["models"].items():
        print(
            f"{model_name}: "
            f"Brier {model_results['brier_raw']:.6f} -> "
            f"{model_results['brier_calibrated']:.6f}"
        )
