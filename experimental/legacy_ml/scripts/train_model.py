import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, RandomizedSearchCV
from sklearn.metrics import classification_report, roc_auc_score, precision_recall_curve, f1_score
from sklearn.ensemble import RandomForestClassifier
import matplotlib.pyplot as plt
import joblib
import os

# === Chargement des fichiers CSV ===


# Définition du chemin vers le dossier "data"
data_folder = os.path.join(os.path.dirname(__file__), "..", "data")

csv_files = [os.path.join(data_folder, "augmented_data.csv")]

# Initialisation de la liste pour stocker les DataFrames
dataframes = []

# Chargement des fichiers CSV
for file_path in csv_files:
    if os.path.exists(file_path):
        print(f"✅ Chargement du fichier : {file_path}")
        df = pd.read_csv(file_path)
        dataframes.append(df)  # Ajout du DataFrame dans la liste
    else:
        print(f"⚠️ Attention : Le fichier {file_path} est introuvable et sera ignoré.")

# Fusion des données si au moins un fichier a été chargé
if dataframes:
    data = pd.concat(dataframes, ignore_index=True)
    print(f"✅ Fusion des données réussie. Nombre total de lignes : {len(data)}")
else:
    raise ValueError("🚨 Aucun fichier CSV valide n'a été trouvé ! Vérifie le dossier 'data'.")

# === Vérification des données ===
print("Vérification des données...")
if "is_fraud" not in data.columns:
    raise ValueError("La colonne cible 'is_fraud' est manquante dans les données.")

# === Réintroduction de la colonne Transaction_Type ===
if "Transaction_Type" not in data.columns:
    print("Ajout de la colonne 'Transaction_Type' avec des valeurs par défaut...")
    data["Transaction_Type"] = np.random.choice(["Deposit", "Withdrawal", "Transfer"], size=len(data))

# Transformation en variables indicatrices (dummy variables)
print("Transformation de 'Transaction_Type' en variables indicatrices...")
data = pd.get_dummies(data, columns=["Transaction_Type"], drop_first=True)

# === Préparation des données ===
print("Préparation des données...")
non_numeric_columns = data.select_dtypes(include=["object"]).columns
if not non_numeric_columns.empty:
    print(f"Colonnes non numériques détectées et supprimées : {list(non_numeric_columns)}")
    data.drop(columns=non_numeric_columns, inplace=True)

# Normalisation des montants
print("Application de la normalisation sur la colonne 'Amount'...")
# Calcule une seule fois la moyenne et l'écart-type
amount_mean = data["Amount"].mean()
amount_std = data["Amount"].std()

# Applique la normalisation avec ces valeurs
data["Normalized_Amount"] = (data["Amount"] - amount_mean) / amount_std


X = data.drop("is_fraud", axis=1)
y = data["is_fraud"]
print("Préparation des données réussie.")

# === Division des données ===
print("Division des données en ensembles d'entraînement et de test...")
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
print(f"Nombre d'exemples d'entraînement : {len(X_train)}")
print(f"Nombre d'exemples de test : {len(X_test)}")
print("Répartition des classes dans le jeu de test :")
print(y_test.value_counts())

# === Augmentation ciblée pour les données légitimes ===
print("Ajout de nouvelles transactions légitimes avec des montants variés...")
low_amount_legitimate = pd.DataFrame({
    "Amount": np.random.uniform(10, 500, size=300),
    "Transaction_Ratio": np.random.uniform(0.01, 0.5, size=300),
    "Log_Amount": np.log1p(np.random.uniform(10, 500, size=300)),
    "Origin_Mod_Destination": np.random.randint(0, 1000, size=300),
    "Transaction_Type_Deposit": 1,
    "Transaction_Type_Transfer": 0,
    "Normalized_Amount": np.random.uniform(-1, 1, size=300),
    "is_fraud": 0  # Transactions légitimes
})
data = pd.concat([data, low_amount_legitimate], ignore_index=True)
print(f"Nombre total de lignes après augmentation ciblée : {len(data)}")

# === Recherche d'hyperparamètres avec RandomizedSearchCV ===
print("Recherche d'hyperparamètres avec RandomizedSearchCV...")
grid_params = {
    'n_estimators': [100, 200, 300],
    'max_depth': [None, 10, 20],
    'min_samples_split': [2, 5],
    'min_samples_leaf': [1, 2]
}

random_search = RandomizedSearchCV(
    RandomForestClassifier(random_state=42, class_weight='balanced'),
    grid_params,
    n_iter=10,
    cv=3,
    scoring='f1',
    n_jobs=-1,
    random_state=42
)
random_search.fit(X_train, y_train)
model = random_search.best_estimator_
print(f"Meilleurs paramètres : {random_search.best_params_}")

# === Entraînement du modèle ===
print("Entraînement du modèle Random Forest...")
model.fit(X_train, y_train)
print("Modèle Random Forest entraîné avec succès.")

# === Optimisation du seuil ===
print("Recherche du meilleur seuil pour la classe `is_fraud`...")
y_pred_proba = model.predict_proba(X_test)[:, 1]
precisions, recalls, thresholds = precision_recall_curve(y_test, y_pred_proba)

# === Test avec différents seuils ===
print("Évaluation du modèle avec différents seuils...")
y_pred_proba = model.predict_proba(X_test)[:, 1]
thresholds = [0.2, 0.3, 0.35, 0.4, 0.5]

for threshold in thresholds:
    y_pred_adjusted = (y_pred_proba > threshold).astype(int)
    print(f"Seuil : {threshold}")
    print(classification_report(y_test, y_pred_adjusted))


# Calculer les F1-scores pour chaque seuil
f1_scores = []
thresholds = thresholds[:-1]  # Ajuster les seuils pour correspondre aux F1-scores

for threshold in thresholds:
    y_pred_adjusted = (y_pred_proba > threshold).astype(int)
    f1 = f1_score(y_test, y_pred_adjusted)
    f1_scores.append(f1)

# Déterminer le seuil avec le meilleur F1-score
best_threshold = thresholds[np.argmax(f1_scores)]
print(f"Meilleur seuil trouvé : {best_threshold:.2f}")


# === Évaluation finale ===
print("Évaluation du modèle avec le meilleur seuil...")
y_pred_adjusted = (y_pred_proba > best_threshold).astype(int)
print(f"F1-Score : {f1_score(y_test, y_pred_adjusted):.2f}")
print("Rapport de classification :")
print(classification_report(y_test, y_pred_adjusted))

# === Comparaison des distributions des probabilités ===
print("Comparaison des distributions des probabilités des classes...")
import seaborn as sns

# Distributions pour l'ensemble d'entraînement
y_train_pred_proba = model.predict_proba(X_train)[:, 1]
train_prob_legit = y_train_pred_proba[y_train == 0]
train_prob_fraud = y_train_pred_proba[y_train == 1]

# Distributions pour l'ensemble de test
test_prob_legit = y_pred_proba[y_test == 0]
test_prob_fraud = y_pred_proba[y_test == 1]

# Statistiques descriptives
print("\n--- Statistiques Descriptives ---")
print("Ensemble d'entraînement :")
print("Classe légitime (0) :")

if train_prob_legit.size > 0:
    print(pd.Series(train_prob_legit).describe())
else:
    print("⚠️ Aucune donnée pour train_prob_legit.")

print("Classe fraude (1) :")
if train_prob_fraud.size > 0:
    print(pd.Series(train_prob_fraud).describe())
else:
    print("⚠️ Aucune donnée pour train_prob_fraud.")

print("\nEnsemble de test :")
print("Classe légitime (0) :")

if test_prob_legit.size > 0:
    print(pd.Series(test_prob_legit).describe())
else:
    print("⚠️ Aucune donnée pour test_prob_legit.")

print("Classe fraude (1) :")

if test_prob_fraud.size > 0:
    print(pd.Series(test_prob_fraud).describe())
else:
    print("⚠️ Aucune donnée pour test_prob_fraud.")


# Visualisation des distributions
sns.histplot(train_prob_legit, color="blue", label="Classe légitime (train)", kde=True, stat="density")
sns.histplot(train_prob_fraud, color="red", label="Classe fraude (train)", kde=True, stat="density")
plt.title("Distributions des probabilités - Entraînement")
plt.legend()
plt.show()

sns.histplot(test_prob_legit, color="blue", label="Classe légitime (test)", kde=True, stat="density")
sns.histplot(test_prob_fraud, color="red", label="Classe fraude (test)", kde=True, stat="density")
plt.title("Distributions des probabilités - Test")
plt.legend()
plt.show()


# === Courbe Precision-Recall ===
plt.figure()
plt.plot(recalls, precisions, label="Precision-Recall Curve")
plt.xlabel("Recall")
plt.ylabel("Precision")
plt.title("Precision-Recall Curve")
plt.legend(loc="lower left")
plt.show()

# === Sauvegarde des paramètres de normalisation pour les autres modèles ===
normalization_path = os.path.join(os.path.dirname(__file__), "..", "models", "normalization_params.pkl")
joblib.dump((amount_mean, amount_std), normalization_path)
print(f"✅ Paramètres de normalisation sauvegardés dans : {normalization_path}")

# === Sauvegarde du modèle optimisé ===
models_folder = os.path.join(os.path.dirname(__file__), "..", "models")
os.makedirs(models_folder, exist_ok=True)

model_path = os.path.join(models_folder, "optimized_random_forest_model.pkl")
joblib.dump(model, model_path)

print(f"✅ Modèle sauvegardé avec succès à : {model_path}")
