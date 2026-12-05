import logging
import numpy as np
import pandas as pd
import shap
from datetime import datetime, timezone

from adaptive_voting import AdaptiveVotingSystem
from pre_crime_detector import PreCrimeDetector
from business_rules import african_business_rules
from dashboard_manager import RealTimeDashboard
from config.settings import THRESHOLDS

from services.reasoning_engine import ReasoningEngine
from services.risk_engine import RiskEngine


ALLOWED_TRANSACTION_TYPES = {
    "TRANSFER",
    "WITHDRAWAL",
    "CASH_OUT",
    "CASH_IN",
    "PAYMENT",
    "DEBIT",
}

ULB_FEATURES = ["Time", *[f"V{i}" for i in range(1, 29)], "Amount"]


class PredictionValidationError(ValueError):
    def __init__(self, details):
        self.details = details if isinstance(details, list) else [details]
        super().__init__("Validation failed")


class PredictionServiceUnavailableError(RuntimeError):
    def __init__(self, details):
        self.details = details if isinstance(details, list) else [details]
        super().__init__("Prediction service unavailable")


class FraudDetectionService:

    def __init__(
        self,
        rf_model,
        xgb_model,
        lgbm_model,
        adaptive_system: AdaptiveVotingSystem,
        pre_crime_system: PreCrimeDetector,
        dashboard: RealTimeDashboard,
        amount_mean: float,
        amount_std: float,
        ulb_rf_model=None,
        ulb_xgb_model=None,
        ulb_lgbm_model=None
    ):

        self.rf_model = rf_model
        self.xgb_model = xgb_model
        self.lgbm_model = lgbm_model

        self.adaptive_system = adaptive_system
        self.pre_crime_system = pre_crime_system
        self.dashboard = dashboard

        self.amount_mean = amount_mean
        self.amount_std = amount_std

        self.ulb_rf_model = ulb_rf_model
        self.ulb_xgb_model = ulb_xgb_model
        self.ulb_lgbm_model = ulb_lgbm_model

        self.reasoning_engine = ReasoningEngine()
        self.risk_engine = RiskEngine()
    
        # SHAP explainers (initialisation sécurisée)
        self.rf_explainer = self._initialize_explainer(self.rf_model, "RandomForest")
        self.xgb_explainer = self._initialize_explainer(self.xgb_model, "XGBoost")
        self.lgbm_explainer = self._initialize_explainer(self.lgbm_model, "LightGBM")

        self.ulb_rf_explainer = self._initialize_explainer(
            self.ulb_rf_model,
            "RandomForestULB",
        )
        self.ulb_xgb_explainer = self._initialize_explainer(
            self.ulb_xgb_model,
            "XGBoostULB",
        )
        self.ulb_lgbm_explainer = self._initialize_explainer(
            self.ulb_lgbm_model,
            "LightGBMULB",
        )
        self.ulb_models_available = all(
            model is not None
            for model in (
                self.ulb_rf_model,
                self.ulb_xgb_model,
                self.ulb_lgbm_model,
            )
        )

    # ------------------------------------------------
    # SAFE SHAP INITIALIZATION
    # ------------------------------------------------
    def _initialize_explainer(self, model, model_name):

        if model is None:
            return None

        try:
            explainer = shap.TreeExplainer(model)   
            logging.info(f"SHAP initialized for {model_name}")
            return explainer

        except Exception as e:
            logging.warning(f"SHAP disabled for {model_name}: {e}")
            return None

    def _get_model_feature_names(self, model):
        if model is None:
            return None

        if hasattr(model, "feature_names_in_"):
            return [str(feature) for feature in model.feature_names_in_]

        if hasattr(model, "feature_name_"):
            return [str(feature) for feature in model.feature_name_]

        return None

    def _select_model_features(self, model, df_features, model_name):
        feature_names = self._get_model_feature_names(model)

        if not feature_names:
            return df_features

        missing_features = [
            feature
            for feature in feature_names
            if feature not in df_features.columns
        ]

        if missing_features:
            logging.error(
                f"{model_name} missing expected features: {missing_features}"
            )
            return None

        return df_features[feature_names]

     
    # ------------------------------------------------
    # SHAP EXPLANATION
    # ------------------------------------------------
    def _compute_shap_explanation(self, model, explainer, df_features, model_name):

        if model is None or explainer is None:
            return []

        try:

            X = self._select_model_features(model, df_features, model_name)

            if X is None:
                return []

            if X.shape[0] > 1:
               X = X.iloc[:1]   

            shap_values = explainer.shap_values(X)

            if isinstance(shap_values, list):
                shap_values = shap_values[-1]

            if shap_values is None or len(shap_values) == 0:
                return []

            values = shap_values[0]
            if values is None or len(values) == 0:
                return []

            features = list(zip(X.columns, values))
            features.sort(key=lambda x: abs(x[1]), reverse=True)

            top_features = features[:3]

            return [
                {
                    "feature": name,
                    "impact": round(float(value), 4)
                }
                for name, value in top_features
            ]

        except Exception as e:
            logging.error(f"SHAP computation error: {e}")
            return []


    # ------------------------------------------------
    # FEATURE ENGINEERING
    # ------------------------------------------------
    def _parse_float_field(self, data, field_name, errors):
        value = data.get(field_name)

        if value is None or value == "":
            errors.append(f"{field_name} is required")
            return None

        if isinstance(value, bool):
            errors.append(f"{field_name} must be a number")
            return None

        try:
            parsed = float(value)
        except (TypeError, ValueError):
            errors.append(f"{field_name} must be a number")
            return None

        if not np.isfinite(parsed):
            errors.append(f"{field_name} must be a finite number")
            return None

        return parsed

    def _parse_int_field(self, data, field_name, errors):
        value = data.get(field_name)

        if value is None or value == "":
            errors.append(f"{field_name} is required")
            return None

        if isinstance(value, bool):
            errors.append(f"{field_name} must be an integer")
            return None

        try:
            parsed_float = float(value)
        except (TypeError, ValueError):
            errors.append(f"{field_name} must be an integer")
            return None

        if not np.isfinite(parsed_float) or not parsed_float.is_integer():
            errors.append(f"{field_name} must be an integer")
            return None

        return int(parsed_float)

    def _validate_transaction_data(self, data: dict) -> dict:
        errors = []

        if not isinstance(data, dict):
            raise PredictionValidationError(["Request body must be a JSON object"])

        amount = self._parse_float_field(data, "Amount", errors)
        origin_id = self._parse_int_field(data, "Origin_ID", errors)
        destination_id = self._parse_int_field(data, "Destination_ID", errors)

        transaction_type_value = data.get("Transaction_Type")
        transaction_type = (
            transaction_type_value.strip().upper()
            if isinstance(transaction_type_value, str)
            else None
        )

        if not transaction_type:
            errors.append("Transaction_Type is required")
        elif transaction_type not in ALLOWED_TRANSACTION_TYPES:
            errors.append(
                f"Transaction_Type must be one of: {', '.join(sorted(ALLOWED_TRANSACTION_TYPES))}"
            )

        if amount is not None and amount <= 0:
            errors.append("Amount must be greater than 0")

        if origin_id is not None and origin_id <= 0:
            errors.append("Origin_ID must be greater than 0")

        if destination_id is not None and destination_id < 0:
            errors.append("Destination_ID must be greater than or equal to 0")

        if errors:
            raise PredictionValidationError(errors)

        normalized = dict(data)
        normalized["Amount"] = amount
        normalized["Origin_ID"] = origin_id
        normalized["Destination_ID"] = destination_id
        normalized["Transaction_Type"] = transaction_type

        if not normalized.get("user_id"):
            normalized["user_id"] = f"user_{origin_id}"

        return normalized

    def extract_features(self, data: dict) -> pd.DataFrame:

        validated_data = self._validate_transaction_data(data)

        amount = validated_data["Amount"]
        origin_id = validated_data["Origin_ID"]
        destination_id = validated_data["Destination_ID"]
        transaction_type = validated_data["Transaction_Type"]

        features = {

            "Amount": amount,
            "Transaction_Ratio": amount / (origin_id + destination_id + 1),
            "Log_Amount": np.log(amount + 1),

            "Origin_Mod_Destination": origin_id * 2 + destination_id,

            "Normalized_Amount": (
                (amount - self.amount_mean) / self.amount_std
                if self.amount_std != 0 else 0
            ),

            "Transaction_Type_Transfer": int(transaction_type == "TRANSFER"),
            "Transaction_Type_Withdrawal": int(transaction_type == "WITHDRAWAL"),
            "Transaction_Type_Cash_Out": int(transaction_type == "CASH_OUT"),
            "Transaction_Type_Cash_In": int(transaction_type == "CASH_IN"),
            "Transaction_Type_Payment": int(transaction_type == "PAYMENT"),
            "Transaction_Type_Debit": int(transaction_type == "DEBIT"),

            "Origin_ID": origin_id,
            "Destination_ID": destination_id
        }

        return pd.DataFrame([features])

    @staticmethod
    def _is_ulb_payload(data):
        if not isinstance(data, dict):
            return False
        required = ["Time", "Amount", *[f"V{i}" for i in range(1, 29)]]
        return all(field in data for field in required)

    def _validate_ulb_data(self, data: dict) -> dict:
        errors = []
        time_value = self._parse_float_field(data, "Time", errors)
        amount = self._parse_float_field(data, "Amount", errors)

        pca_values = {}
        for index in range(1, 29):
            pca_values[f"V{index}"] = self._parse_float_field(
                data,
                f"V{index}",
                errors,
            )

        if amount is not None and amount <= 0:
            errors.append("Amount must be greater than 0")

        if errors:
            raise PredictionValidationError(errors)

        normalized = dict(data)
        normalized["Time"] = time_value
        normalized["Amount"] = amount
        normalized.update(pca_values)
        return normalized

    def extract_ulb_features(self, data: dict) -> pd.DataFrame:
        validated_data = self._validate_ulb_data(data)
        return pd.DataFrame(
            [{feature: validated_data[feature] for feature in ULB_FEATURES}]
        )


    # ------------------------------------------------
    # MAIN ANALYSIS
    # ------------------------------------------------
    def analyze_transaction(self, data: dict):

        logging.info("FraudDetectionService.analyze_transaction")

        ulb_mode = self.ulb_models_available and self._is_ulb_payload(data)

        if ulb_mode:
            validated_data = self._validate_ulb_data(data)
            df_features = self.extract_ulb_features(validated_data)

            amount = validated_data["Amount"]
            origin_id = 0
            destination_id = 0
            transaction_type = "TRANSFER"
            user_id = validated_data.get("user_id", "ulb_request")

            rf_model = self.ulb_rf_model
            xgb_model = self.ulb_xgb_model
            lgbm_model = self.ulb_lgbm_model
            rf_explainer = self.ulb_rf_explainer
            xgb_explainer = self.ulb_xgb_explainer
            lgbm_explainer = self.ulb_lgbm_explainer
        else:
            validated_data = self._validate_transaction_data(data)
            df_features = self.extract_features(validated_data)

            amount = validated_data["Amount"]
            origin_id = validated_data["Origin_ID"]
            destination_id = validated_data["Destination_ID"]
            transaction_type = validated_data["Transaction_Type"]
            user_id = validated_data.get("user_id", f"user_{origin_id}")

            rf_model = self.rf_model
            xgb_model = self.xgb_model
            lgbm_model = self.lgbm_model
            rf_explainer = self.rf_explainer
            xgb_explainer = self.xgb_explainer
            lgbm_explainer = self.lgbm_explainer

        # Behavior analysis
        pre_crime_result = self.pre_crime_system.analyze_user_behavior(
            user_id,
            {
                "amount": amount,
                "transaction_type": transaction_type,
                "origin_id": origin_id,
                "destination_id": destination_id,
                "timestamp": datetime.now(timezone.utc)
            }
        )

        # SHAP explanations
        rf_shap = self._compute_shap_explanation(
            rf_model,
            rf_explainer,
            df_features,
            "random_forest"
        )
        xgb_shap = self._compute_shap_explanation(
            xgb_model,
            xgb_explainer,
            df_features,
            "xgboost"
        )
        lgbm_shap = self._compute_shap_explanation(
            lgbm_model,
            lgbm_explainer,
            df_features,
            "lightgbm"
        )



        # envoyer SHAP au dashboard
        self.dashboard.update_model_explanations({
            "random_forest": rf_shap,
            "xgboost": xgb_shap,
            "lightgbm": lgbm_shap
        })

        # Business rules
        african_business_rules({
            "amount": amount,
            "transaction_type": transaction_type,
            "origin_id": origin_id,
            "destination_id": destination_id
        })
        

        # Model predictions
        rf_proba = self._predict_model(
            rf_model,
            df_features,
            "random_forest"
        )

        xgb_proba = self._predict_model(
            xgb_model,
            df_features,
            "xgboost"
        )

        lgbm_proba = self._predict_model(
             lgbm_model,
             df_features,
             "lightgbm"
        )

        valid_probabilities = [
            probability
            for probability in [rf_proba, xgb_proba, lgbm_proba]
            if probability is not None and np.isfinite(probability)
        ]

        if not valid_probabilities:
            raise PredictionServiceUnavailableError(
                ["No model returned a valid probability"]
            )
        
        
        risk_score = self.risk_engine.calculate_score([
            rf_proba,
            xgb_proba,
            lgbm_proba
        ])

        risk_level = self.risk_engine.risk_level(risk_score)    
        predictions = {

            "random_forest": {
                "probability": rf_proba,
                "prediction": "Fraud" if rf_proba is not None and rf_proba > THRESHOLDS["random_forest"] else "Legitimate"
            },

            "xgboost": {
                "probability": xgb_proba,
                "prediction": "Fraud" if xgb_proba is not None and xgb_proba > THRESHOLDS["xgboost"] else "Legitimate"
            },

            "lightgbm": {
                "probability": lgbm_proba,
                "prediction": "Fraud" if lgbm_proba is not None and lgbm_proba > THRESHOLDS["lightgbm"] else "Legitimate"
            }
        }

        # Voting
        raw_probability = self.adaptive_system.get_weighted_prediction(
            {k: {"probability": v["probability"] or 0.0} for k, v in predictions.items()}
        )

        avg_probability = self.risk_engine.calibrate_probability([
            rf_proba,
            xgb_proba,
            lgbm_proba

        ])   


        fraud_votes = sum(
            1 for v in predictions.values()
            if v["prediction"] == "Fraud"
        )


        weighted_prediction = raw_probability
        
        if fraud_votes >= 2:
            final_prediction = "Fraud"
            action = "BLOCKED"

        elif (
    weighted_prediction >= 0.60
    or pre_crime_result.get("risk_score", 0) >= 40
):
            final_prediction = "Suspicious"
            action = "MANUAL_REVIEW"

        else:
              final_prediction = "Legitimate"
              action = "APPROVED"

        amount_deviation = np.log1p(
    abs(amount - self.amount_mean) / (self.amount_std + 1e-6)
)

        reasoning = self.reasoning_engine.generate_reasoning(
            predictions,
            {
                "random_forest": rf_shap,
                "xgboost": xgb_shap,
                "lightgbm": lgbm_shap
            },
            pre_crime_result.get("risk_score", 0),
            amount_deviation
        )

        explanation = self._build_explanation(
            predictions=predictions,
            avg_probability=avg_probability,
            amount=amount,
            transaction_type=transaction_type,
            pre_crime_result=pre_crime_result,
            estimated_loss=0,
            recommended_action=action,
            reasoning=reasoning
        )

        return {

            "individual_predictions": {

                "random_forest": {
                    "prediction": predictions["random_forest"]["prediction"],
                    "probability": rf_proba
                },

                "xgboost": {
                    "prediction": predictions["xgboost"]["prediction"],
                    "probability": xgb_proba
                },

                "lightgbm": {
                    "prediction": predictions["lightgbm"]["prediction"],
                    "probability": lgbm_proba
                }
            },
             "risk": {
    "score": round(risk_score or 0.0, 1),
    "level": risk_level
},

            "final_decision": {
    "prediction": final_prediction,
    "action": action,
    "confidence": round(avg_probability * 100, 1),
    "average_probability": round(avg_probability, 4),
    "consensus": f"{fraud_votes}/3"
            },

            "model_explanations": {
                "random_forest": rf_shap,
                "xgboost": xgb_shap,
                "lightgbm": lgbm_shap
            },

            "explanation": explanation
        }


    # ------------------------------------------------
    # EXPLANATION
    # ------------------------------------------------
    def _build_explanation(
        self,
        *,
        predictions,
        avg_probability,
        amount,
        transaction_type,
        pre_crime_result,
        estimated_loss,
        recommended_action,
        reasoning=None
    ):

        signals = []

        deviation = abs(amount - self.amount_mean) / (self.amount_std + 1e-6)
        signals.append(f"amount deviation {round(deviation,2)}")

        behavior_score = pre_crime_result.get("risk_score", 0)
        signals.append(f"behavior score {behavior_score}")

        fraud_models = [
            name for name, info in predictions.items()
            if info["prediction"] == "Fraud"
        ]

        signals.append(f"{len(fraud_models)} models flagged fraud")

        return {
            "signals": signals,
            "behavior_score": behavior_score,
            "reasoning": reasoning
        }
       

    # ------------------------------------------------
    # MODEL PREDICTION
    # ------------------------------------------------
    def _predict_model(self, model, df, model_name):

        if model is None:
            return None

        try:

            X = self._select_model_features(model, df, model_name)

            if X is None:
                return None

            proba = float(model.predict_proba(X)[0][1])

            if not np.isfinite(proba) or proba < 0 or proba > 1:
                logging.error(f"{model_name} returned invalid probability: {proba}")
                return None

            logging.info(f"{model_name} probability {proba}")

            return proba
        

        except Exception as e:
            logging.error(f"{model_name} prediction error: {e}")
            return None
