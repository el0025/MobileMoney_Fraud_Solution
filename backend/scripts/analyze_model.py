import joblib
import numpy as np

# Charger le modèle depuis le fichier
model_path = 'model.pkl'  # Chemin vers votre modèle
try:
    model = joblib.load(model_path)
    print("Modèle chargé avec succès.")
except Exception as e:
    print("Erreur lors du chargement du modèle :", e)
    exit()

# Vérifier les classes cibles du modèle
if hasattr(model, "classes_"):
    print("Classes prédictibles par le modèle :", model.classes_)
else:
    print("Le modèle ne contient pas d'attribut 'classes_'.")

# Vérifier si le modèle peut retourner des probabilités
if hasattr(model, "predict_proba"):
    print("Le modèle peut retourner des probabilités.")
else:
    print("Le modèle ne peut pas retourner des probabilités.")

# Vérifier les colonnes/features utilisées
if hasattr(model, "feature_names_in_"):
    print("Colonnes utilisées par le modèle :", model.feature_names_in_)
else:
    print("Impossible de trouver les colonnes utilisées par le modèle.")

# Tester une prédiction sur un exemple fictif
example = np.array([[100.0, 1]])  # Exemple fictif (montant = 100, localisation = 1)
try:
    prediction = model.predict(example)
    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(example)
        print(f"Prédiction : {prediction}, Probabilités : {probabilities}")
    else:
        print(f"Prédiction : {prediction}")
except Exception as e:
    print("Erreur lors de la prédiction :", e)
