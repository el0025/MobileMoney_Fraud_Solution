import numpy as np

class RiskEngine:

    def calibrate_probability(self, probabilities):
        valid = [p for p in probabilities if p is not None]

        if not valid:
            return 0.0

        avg = np.mean(valid)
        calibrated = 1 / (1 + np.exp(-5 * (avg - 0.5)))

        return float(calibrated)

    def calculate_score(self, probabilities):
        calibrated = self.calibrate_probability(probabilities)

        return int(calibrated * 100)


    def risk_level(self, score):

        if score >= 80:
            return "CRITICAL"

        if score >= 60:
            return "HIGH"

        if score >= 30:
            return "MEDIUM"

        return "LOW"
