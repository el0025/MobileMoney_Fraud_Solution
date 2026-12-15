import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier

MODEL_PATH = "backend/models/optimized_random_forest_model.pkl"
DATA_PATH = "backend/data/transactions_report.csv"

def retrain_model():
    data = pd.read_csv(DATA_PATH)
    X = data.drop(columns=["is_fraud"], errors='ignore')
    y = data["is_fraud"]

    model = RandomForestClassifier(n_estimators=200, random_state=42)
    model.fit(X, y)

    joblib.dump(model, MODEL_PATH)
    print("✅ Modèle réentraîné automatiquement.")
