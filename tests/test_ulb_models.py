import sys
import datetime
from pathlib import Path

import joblib
import jwt
import pandas as pd
import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from calibration import find_creditcard_path  # noqa: E402


ULB_FEATURES = ["Time", *[f"V{i}" for i in range(1, 29)], "Amount"]


@pytest.mark.skipif(
    not any(
        path.exists()
        for path in [
            BACKEND_DIR / "data" / "creditcard.csv",
            BACKEND_DIR / "backend" / "data" / "creditcard.csv",
        ]
    ),
    reason="creditcard.csv absent de l'espace de travail",
)
@pytest.mark.parametrize(
    "filename",
    [
        "rf_ulb.pkl",
        "xgb_ulb.pkl",
        "lgbm_ulb.pkl",
        "rf_ulb_calibrated.pkl",
        "xgb_ulb_calibrated.pkl",
        "lgbm_ulb_calibrated.pkl",
    ],
)
def test_ulb_models_load_and_predict(filename):
    model_path = BACKEND_DIR / "models" / filename
    if not model_path.exists():
        pytest.skip(f"{filename} absent")

    data = pd.read_csv(find_creditcard_path(), nrows=2)
    row = data.iloc[[0]][ULB_FEATURES]

    model = joblib.load(model_path)
    probabilities = model.predict_proba(row)

    assert probabilities.shape == (1, 2)
    assert 0 <= probabilities[0, 1] <= 1


@pytest.mark.skipif(
    not any(
        path.exists()
        for path in [
            BACKEND_DIR / "data" / "creditcard.csv",
            BACKEND_DIR / "backend" / "data" / "creditcard.csv",
        ]
    ),
    reason="creditcard.csv absent de l'espace de travail",
)
def test_predict_accepts_ulb_payload(backend_app):
    data = pd.read_csv(find_creditcard_path(), nrows=1)
    payload = data.iloc[0][ULB_FEATURES].astype(float).to_dict()
    access_token = jwt.encode(
        {
            "type": "access",
            "email": "admin@test.local",
            "role": "admin",
            "exp": datetime.datetime.now(datetime.UTC)
            + datetime.timedelta(minutes=15),
        },
        "test-jwt-secret-with-at-least-32-bytes",
        algorithm="HS256",
    )

    response = backend_app.app.test_client().post(
        "/predict",
        headers={
            "Authorization": f"Bearer {access_token}",
            "x-api-key": "test-api-key",
        },
        json=payload,
    )

    assert response.status_code == 200
    response_payload = response.get_json()
    assert "final_decision" in response_payload
    assert response_payload["final_decision"]["prediction"] in {
        "Fraud",
        "Suspicious",
        "Legitimate",
    }
