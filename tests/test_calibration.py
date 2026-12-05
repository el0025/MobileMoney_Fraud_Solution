import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from calibration import find_creditcard_path, run_calibration


@pytest.mark.skipif(
    not any(
        path.exists()
        for path in [
            Path("backend/data/creditcard.csv"),
            Path("backend/backend/data/creditcard.csv"),
        ]
    ),
    reason="creditcard.csv absent de l'espace de travail",
)
def test_platt_calibration_produces_coherent_probabilities():
    dataset_path = find_creditcard_path()
    assert dataset_path.exists()

    results = run_calibration(random_state=42)

    assert set(results["models"]) == {"random_forest", "xgboost"}
    assert results["evaluation_frauds"] > 0

    for model_name, model_results in results["models"].items():
        calibrated_probabilities = model_results[
            "calibrated_probabilities"
        ]
        assert calibrated_probabilities.shape[0] > 0
        assert np.all(calibrated_probabilities >= 0)
        assert np.all(calibrated_probabilities <= 1)

        assert model_results["brier_calibrated"] <= (
            model_results["brier_raw"] + 1e-6
        ), (
            f"{model_name} : la calibration n'a pas réduit le score "
            "de Brier"
        )
