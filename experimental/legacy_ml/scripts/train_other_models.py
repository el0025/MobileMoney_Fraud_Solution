import pandas as pd
import numpy as np
import os
import joblib
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, precision_recall_curve, f1_score
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

# === Chargement des paramètres de normalisation ===
norm_path = os.path.join(os.path.dirname(__file__), "..", "models", "normalization_params.pkl")
amount_mean, amount_std = joblib.load(norm_path)
print(f"✅ Paramètres de normalisation chargés : mean = {amount_mean:.2f}, std = {amount_std:.2f}")

# === Chargement des données ===
data_path = os.path.join(os.path.dirname(__file__), "..", "data", "augmented_data.csv")
data = pd.read_csv(data_path)

# === Prétraitement ===
if "Transaction_Type" not in data.columns:
    data["Transaction_Type"] = np.random.choice(["Deposit", "Withdrawal", "Transfer"], size=len(data))

# Encodage
data["Transaction_Type_Transfer"] = (data["Transaction_Type"] == "Transfer").astype(int)
data["Transaction_Type_Withdrawal"] = (data["Transaction_Type"] == "Withdrawal").astype(int)
data.drop(columns=["Transaction_Type"], inplace=True)

# Nettoyage
non_numeric_columns = data.select_dtypes(include=["object"]).columns
data.drop(columns=non_numeric_columns, inplace=True)

# Normalisation cohérente
data["Normalized_Amount"] = (data["Amount"] - amount_mean) / amount_std

X = data.drop("is_fraud", axis=1)
y = data["is_fraud"]
X_train, X_test, y_train, y_test = train_test_split(X, y, stratify=y, test_size=0.2, random_state=42)

# === Fonction utilitaire pour seuil optimal ===
def find_best_threshold(y_true, y_probs):
    precisions, recalls, thresholds = precision_recall_curve(y_true, y_probs)
    f1_scores = 2 * (precisions * recalls) / (precisions + recalls + 1e-6)
    best_threshold = thresholds[np.argmax(f1_scores)]
    return best_threshold, f1_scores[np.argmax(f1_scores)]

# === 🔁 XGBoost ===
print("\n🔁 Entraînement du modèle XGBoost avec seuil optimal...")

xgb_model = XGBClassifier(use_label_encoder=False, eval_metric='logloss', scale_pos_weight=5, random_state=42)
xgb_model.fit(X_train, y_train)

xgb_probs = xgb_model.predict_proba(X_test)[:, 1]
xgb_best_thresh, xgb_best_f1 = find_best_threshold(y_test, xgb_probs)
xgb_preds = (xgb_probs > xgb_best_thresh).astype(int)

print(f"✅ Seuil optimal XGBoost : {xgb_best_thresh:.2f} | F1-score : {xgb_best_f1:.2f}")
print(classification_report(y_test, xgb_preds))
joblib.dump(xgb_model, os.path.join(os.path.dirname(__file__), "..", "models", "xgb_model_optimized.pkl"))

# === 🔁 LightGBM ===
print("\n🔁 Entraînement du modèle LightGBM avec seuil optimal...")

lgbm_model = LGBMClassifier(class_weight='balanced', random_state=42)
lgbm_model.fit(X_train, y_train)

lgbm_probs = lgbm_model.predict_proba(X_test)[:, 1]
lgbm_best_thresh, lgbm_best_f1 = find_best_threshold(y_test, lgbm_probs)
lgbm_preds = (lgbm_probs > lgbm_best_thresh).astype(int)

print(f"✅ Seuil optimal LightGBM : {lgbm_best_thresh:.2f} | F1-score : {lgbm_best_f1:.2f}")
print(classification_report(y_test, lgbm_preds))
joblib.dump(lgbm_model, os.path.join(os.path.dirname(__file__), "..", "models", "lgbm_model_optimized.pkl"))
