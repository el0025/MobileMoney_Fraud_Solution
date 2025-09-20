import pandas as pd
import os

# === Définition des chemins ===
base_dir = os.path.dirname(__file__)
data_folder = os.path.join(base_dir, "..", "data")
original_file = os.path.join(data_folder, "augmented_data.csv")
clean_file = os.path.join(data_folder, "clean_augmented_data.csv")

# === Chargement du fichier original ===
print(f"📂 Chargement depuis : {original_file}")
df = pd.read_csv(original_file)

# === Suppression des lignes artificielles (basées sur des seuils typiques de génération manuelle) ===
print("🧹 Suppression des lignes légitimes artificielles...")
filtered_df = df[~((df["is_fraud"] == 0) & (df["Amount"] < 600) & (df["Transaction_Ratio"] < 0.6))]

# === Sauvegarde du fichier nettoyé ===
filtered_df.to_csv(clean_file, index=False)
print(f"✅ Fichier nettoyé sauvegardé dans : {clean_file}")
print(f"📊 Nombre de lignes conservées : {len(filtered_df)}")
