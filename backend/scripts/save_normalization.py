import pandas as pd
import numpy as np
import os
import joblib

# === Chemin vers le fichier de données ===
data_folder = os.path.join(os.path.dirname(__file__), "..", "data")
file_path = os.path.join(data_folder, "augmented_data.csv")

# === Vérification et chargement ===
if not os.path.exists(file_path):
    raise FileNotFoundError(f"Fichier introuvable : {file_path}")

data = pd.read_csv(file_path)

# === Vérification de la colonne Amount ===
if "Amount" not in data.columns:
    raise ValueError("🚨 La colonne 'Amount' est absente du fichier.")

# === Calcul des paramètres de normalisation ===
amount_mean = data["Amount"].mean()
amount_std = data["Amount"].std()

print(f"✅ Moyenne: {amount_mean:.2f} | Écart-type: {amount_std:.2f}")

# === Sauvegarde ===
models_folder = os.path.join(os.path.dirname(__file__), "..", "models")
os.makedirs(models_folder, exist_ok=True)

normalization_path = os.path.join(models_folder, "normalization_params.pkl")
joblib.dump((amount_mean, amount_std), normalization_path)

print(f"✅ Fichier 'normalization_params.pkl' créé dans : {normalization_path}")
