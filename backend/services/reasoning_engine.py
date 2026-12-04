class ReasoningEngine:

    def generate_reasoning(
        self,
        predictions,
        shap_explanations,
        behavior_score,
        amount_deviation
    ):

        reasoning = []

        # -------------------------------
        # Model consensus
        # -------------------------------
        fraud_models = [
            name for name, p in predictions.items()
            if p["prediction"] == "Fraud"
        ]

        if len(fraud_models) >= 2:
            reasoning.append(
                f"strong model consensus detected ({len(fraud_models)} models)"
            )
        elif len(fraud_models) == 1:
            reasoning.append(
                "partial model agreement detected"
            )
        else:
            reasoning.append(
                "models mostly consider transaction legitimate"
            )

        # -------------------------------
        # Amount anomaly
        # -------------------------------
        if amount_deviation > 4:
            reasoning.append(
                "transaction amount deviates significantly from normal distribution"
            )
        elif amount_deviation > 2:
            reasoning.append(
                "transaction amount slightly above normal statistical range"
            )

        # -------------------------------
        # Behavior risk
        # -------------------------------
        if behavior_score > 70:
            reasoning.append(
                "high behavioral fraud risk detected"
            )
        elif behavior_score > 40:
            reasoning.append(
                "moderate behavioral anomaly detected"
            )

        # -------------------------------
        # Key SHAP feature
        # -------------------------------
        important_features = []

        for model in shap_explanations.values():
            if model:
                important_features.append(model[0]["feature"])

        if important_features:
            most_common = max(
                set(important_features),
                key=important_features.count
            )

            reasoning.append(
                f"key fraud factor identified: {most_common}"
            )

        return reasoning