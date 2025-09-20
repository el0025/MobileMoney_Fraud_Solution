import pandas as pd
import matplotlib.pyplot as plt

# === Chargement des données augmentées ===
print("Chargement des données augmentées...")
data = pd.read_csv("augmented_data.csv")

# === Filtrer les transactions légitimes ===
legitimate_data = data[data["is_fraud"] == 0]  # Transactions légitimes
print(f"Nombre de transactions légitimes : {len(legitimate_data)}")

# === Statistiques descriptives ===
print("\n--- Statistiques Descriptives pour les Transactions Légitimes ---")
print(legitimate_data.describe())

# === Vérifier la diversité des types de transactions ===
if "Transaction_Type" in legitimate_data.columns:
    print("\n--- Répartition des Types de Transactions ---")
    print(legitimate_data["Transaction_Type"].value_counts())
else:
    print("\nAucune colonne 'Transaction_Type' trouvée dans les données.")

# === Vérifier la diversité dans d'autres colonnes ===
print("\n--- Analyse de la Distribution des Montants ---")
print(legitimate_data["Amount"].describe())

# Visualiser la distribution des montants
plt.hist(legitimate_data["Amount"], bins=20, color="green", alpha=0.7)
plt.title("Distribution des Montants pour les Transactions Légitimes")
plt.xlabel("Montant")
plt.ylabel("Fréquence")
plt.show()

# === Distribution d'autres caractéristiques ===
if "Transaction_Ratio" in legitimate_data.columns:
    plt.hist(legitimate_data["Transaction_Ratio"], bins=20, color="orange", alpha=0.7)
    plt.title("Distribution de Transaction_Ratio pour les Transactions Légitimes")
    plt.xlabel("Transaction_Ratio")
    plt.ylabel("Fréquence")
    plt.show()
else:
    print("\nAucune colonne 'Transaction_Ratio' trouvée dans les données.")
