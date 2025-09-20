import os
import pandas as pd

# 🔹 Définir le chemin du fichier CSV
BASE_DIR = os.path.dirname(os.path.abspath(__file__))  # Récupère le chemin du script actuel
CSV_PATH = os.path.join(BASE_DIR, "..", "data", "augmented_data.csv")  # Aller dans backend/data/

# 🔹 Vérifier si le fichier existe avant de le charger
if not os.path.exists(CSV_PATH):
    print(f"❌ ERREUR : Le fichier {CSV_PATH} n'existe pas ! Vérifie son emplacement.")
    exit(1)  # Arrêter le script si le fichier est introuvable

# 🔹 Charger les données
data = pd.read_csv(CSV_PATH)

# 🔹 Vérification des classes disponibles
print("✅ Distribution des classes dans les données :")
print(data["is_fraud"].value_counts())

# 🔹 Extraire 5 exemples légitimes et 5 exemples frauduleux
legit_samples = data[data["is_fraud"] == 0].sample(5, random_state=42)
fraud_samples = data[data["is_fraud"] == 1].sample(5, random_state=42)

# 🔹 Afficher les échantillons
print("\n=== ✅ 5 Transactions Légitimes ===")
print(legit_samples)

print("\n=== ❌ 5 Transactions Frauduleuses ===")
print(fraud_samples)

# 🔹 Sauvegarder les échantillons pour référence future
LEGIT_CSV_PATH = os.path.join(BASE_DIR, "legit_samples.csv")
FRAUD_CSV_PATH = os.path.join(BASE_DIR, "fraud_samples.csv")

legit_samples.to_csv(LEGIT_CSV_PATH, index=False)
fraud_samples.to_csv(FRAUD_CSV_PATH, index=False)

print(f"\n✅ Échantillons sauvegardés dans :\n - {LEGIT_CSV_PATH}\n - {FRAUD_CSV_PATH}")
