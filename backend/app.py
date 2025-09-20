from flask import Flask, request, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
import pandas as pd
import joblib
import os
import logging
import numpy as np
from sklearn.metrics import roc_auc_score, accuracy_score, f1_score, classification_report
import pickle
import sqlite3
from datetime import datetime
from flask import jsonify

# Seuil configurable (valeur par défaut : 0.35)
FRAUD_THRESHOLD = 0.35

# Seuils personnalisés pour les modèles xgboost et lightgbm
THRESHOLDS = {
    "random_forest": 0.30,
    "xgboost": 0.32,
    "lightgbm": 0.35
}



# Configuration de l'application
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///transactions.db')
app = Flask(__name__)
CORS(app)
CORS(app, resources={r"/*": {"origins": "*"}})

app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ✅ Création automatique du dossier instance et de la base si elle n’existe pas
os.makedirs("instance", exist_ok=True)

db_path = os.path.join("instance", "transactions.db")
if not os.path.exists(db_path):
    with app.app_context():
        db.create_all()
        logging.info("✅ Base de données créée automatiquement car elle n'existait pas.")
else:
    logging.info("📁 Base de données existante détectée – aucune création nécessaire.")


# Chargement des modèles
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))  # Récupère le dossier du script
MODEL_PATH = os.path.join(BASE_DIR, "models", "optimized_random_forest_model.pkl")

try:
    normalization_path = os.path.join(BASE_DIR, "models", "normalization_params.pkl")
    amount_mean, amount_std = joblib.load(normalization_path)
    logging.info("✅ Paramètres de normalisation chargés avec succès.")
except Exception as e:
    amount_mean, amount_std = 0, 1  # Valeurs par défaut de secours
    logging.warning(f"⚠️ Impossible de charger les paramètres de normalisation : {e}")


try:
    model = joblib.load(MODEL_PATH)
    logging.info("✅ Modèle Random Forest chargé avec succès.")
    print("✅ Modèle chargé avec succès :", model)
except Exception as e:
    logging.error(f"❌ Erreur lors du chargement du modèle : {e}")
    model = None

# Chargement des modèles optimisés
try:
    xgb_model = joblib.load(os.path.join(BASE_DIR, "models", "xgb_model_optimized.pkl"))
    logging.info("✅ Modèle XGBoost optimisé chargé avec succès.")
except Exception as e:
    xgb_model = None
    logging.warning(f"⚠️ Erreur lors du chargement du modèle XGBoost optimisé : {e}")

try:
    lgbm_model = joblib.load(os.path.join(BASE_DIR, "models", "lgbm_model_optimized.pkl"))
    logging.info("✅ Modèle LightGBM optimisé chargé avec succès.")
except Exception as e:
    lgbm_model = None
    logging.warning(f"⚠️ Erreur lors du chargement du modèle LightGBM optimisé : {e}")



# Modèle pour la base de données
class Transaction(db.Model):
    __tablename__ = 'transactions'
    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    transaction_ratio = db.Column(db.Float, nullable=True)
    log_amount = db.Column(db.Float, nullable=True)
    origin_mod_destination = db.Column(db.Integer, nullable=True)
    transaction_type = db.Column(db.String(50), nullable=False)
    origin_id = db.Column(db.Integer, nullable=False)
    destination_id = db.Column(db.Integer, nullable=False)
    prediction = db.Column(db.String(20), nullable=False)
    probability = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=db.func.current_timestamp())

    # 👇 COLLE la fonction ici (bien indentée)
    def to_dict(self):
        def safe_convert(value, convert_func):
            try:
                if isinstance(value, bytes):
                    try:
                        return convert_func(int.from_bytes(value, byteorder='little'))
                    except:
                        try:
                            return convert_func(value.decode('utf-8'))
                        except:
                            return None
                return convert_func(value) if value is not None else None
            except (ValueError, TypeError):
                return None

        try:
            return {
                'id': safe_convert(self.id, int),
                'amount': safe_convert(self.amount, float),
                'transaction_ratio': safe_convert(self.transaction_ratio, float),
                'log_amount': safe_convert(self.log_amount, float),
                'origin_mod_destination': safe_convert(self.origin_mod_destination, int),
                'transaction_type': safe_convert(self.transaction_type, str),
                'origin_id': safe_convert(self.origin_id, int),
                'destination_id': safe_convert(self.destination_id, int),
                'prediction': safe_convert(self.prediction, str),
                'probability': safe_convert(self.probability, float),
                'date': self.date.strftime('%Y-%m-%d %H:%M:%S') if self.date else None
            }
        except Exception as e:
            logging.warning(f"⛔ Erreur dans to_dict() : {e}")
            return {}



# Favicom
@app.route('/favicon.ico')
def favicon():
    return '', 204  # Réponse vide avec le code 204 (No Content)

# json
@app.route('/')
def home():
    return jsonify({"message": "Bienvenue sur l'API ! Cette route est fonctionnelle."}), 200



# Route pour prédire une transaction
@app.route('/predict', methods=['POST'])
def predict():
    try:
        data = request.json
        logging.info(f"Données reçues pour prédiction : {data}")

        # Validation et conversion
        amount = float(data["Amount"])
        origin_id = int(data["Origin_ID"])
        destination_id = int(data["Destination_ID"])
        transaction_type = data["Transaction_Type"].upper()

        # Calcul des features
        features = {
            'Amount': amount,
            'Transaction_Ratio': amount / (origin_id + destination_id + 1),
            'Log_Amount': np.log(amount + 1),
            'Origin_Mod_Destination': origin_id * 2 + destination_id,
            'Normalized_Amount': (amount - amount_mean) / amount_std,
            'Transaction_Type_Transfer': 1 if transaction_type == "TRANSFER" else 0,
            'Transaction_Type_Withdrawal': 1 if transaction_type == "WITHDRAWAL" else 0
        }

        # Création du DataFrame
       



        # Construction complète du DataFrame pour tous les modèles
        df_full = pd.DataFrame([features])
        logging.info(f"DataFrame complet pour tous les modèles :\n{df_full.to_string()}")

        # Pour chaque modèle, on construit le DataFrame avec ses colonnes attendues
        df_rf = df_full[model.feature_names_in_] if model else None
        df_xgb = df_full[xgb_model.feature_names_in_] if xgb_model else None
        df_lgbm = df_full[lgbm_model.feature_names_in_] if lgbm_model else None

        # Prédictions avec seuil configurable
        probability = model.predict_proba(df_rf)[0][1] if model else None
        prediction = "Fraud" if probability and probability > THRESHOLDS["random_forest"] else "Legitimate"

        xgb_probability = xgb_model.predict_proba(df_xgb)[0][1] if xgb_model else None
        xgb_prediction = "Fraud" if xgb_probability and xgb_probability > THRESHOLDS["xgboost"] else "Legitimate"

        lgbm_probability = lgbm_model.predict_proba(df_lgbm)[0][1] if lgbm_model else None
        lgbm_prediction = "Fraud" if lgbm_probability and lgbm_probability > THRESHOLDS["lightgbm"] else "Legitimate"


        # Enregistrement en base
        transaction = Transaction(
    amount=amount,
    transaction_ratio=features['Transaction_Ratio'],
    log_amount=features['Log_Amount'],
    origin_mod_destination=features['Origin_Mod_Destination'],
    transaction_type=data['Transaction_Type'],
    origin_id=origin_id,
    destination_id=destination_id,
    prediction=prediction,
    probability=round(probability, 2),
    date=datetime.utcnow()  # ✅ ajout ici
)

        
        db.session.add(transaction)
        db.session.commit()
        logging.info(f"✅ Transaction enregistrée : {transaction.to_dict()}")

        return jsonify({
    'random_forest': {
        'prediction': prediction,
        'probability': float(probability) if probability is not None else None
    },
    'xgboost': {
        'prediction': xgb_prediction,
        'probability': float(xgb_probability) if xgb_probability is not None else None
    },
    'lightgbm': {
        'prediction': lgbm_prediction,
        'probability': float(lgbm_probability) if lgbm_probability is not None else None

    }
})

    except Exception as e:
        logging.error(f"❌ Erreur dans /predict : {e}", exc_info=True)
        return jsonify({'error': str(e), 'expected_features': model.feature_names_in_.tolist()}), 500


# Route pour récupérer toutes les transactions
@app.route('/transactions', methods=['GET'])
def get_transactions():
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))

        transactions = Transaction.query.order_by(Transaction.date.desc()).paginate(page=page, per_page=per_page, error_out=False)

        results = []

        for t in transactions.items:
            try:
                results.append(t.to_dict())
            except Exception as e:
                logging.warning(f"⛔ Erreur lors de la conversion d'une transaction : {e}")
                logging.warning(f"Transaction ignorée : {t}")

        return jsonify({
            'transactions': results,
            'total': transactions.total,
            'pages': transactions.pages,
            'current_page': transactions.page
        })

    except Exception as e:
        logging.error(f"❌ Erreur dans /transactions : {e}")
        return jsonify({'error': 'Erreur lors de la récupération des transactions.'}), 500



        # Route pour récupérer les métriques du modèle

@app.route('/metrics', methods=['GET'])
def get_metrics():
    try:
        test_data = pd.read_csv("data/augmented_data.csv")

        if "Origin_ID" not in test_data.columns:
            test_data["Origin_ID"] = np.random.randint(1, 1000, size=len(test_data))
        if "Destination_ID" not in test_data.columns:
            test_data["Destination_ID"] = np.random.randint(1, 1000, size=len(test_data))

        test_data["Transaction_Ratio"] = test_data["Amount"] / (test_data["Origin_ID"] + test_data["Destination_ID"] + 1)
        test_data["Log_Amount"] = np.log(test_data["Amount"] + 1)
        test_data["Origin_Mod_Destination"] = test_data["Origin_ID"] * 2 + test_data["Destination_ID"]

        if "Transaction_Type_Transfer" not in test_data.columns:
            test_data["Transaction_Type_Transfer"] = 0
        if "Transaction_Type_Withdrawal" not in test_data.columns:
            test_data["Transaction_Type_Withdrawal"] = 0

        if "Normalized_Amount" not in test_data.columns:
            test_data["Normalized_Amount"] = (test_data["Amount"] - amount_mean) / amount_std

        X = test_data.drop("is_fraud", axis=1)
        y = test_data["is_fraud"]
        metrics = {}

        # ✅ Random Forest
        y_proba_rf = model.predict_proba(X[model.feature_names_in_])[:, 1]
        y_pred_rf = (y_proba_rf >= THRESHOLDS["random_forest"]).astype(int)
        metrics["random_forest"] = {
            "accuracy": round(accuracy_score(y, y_pred_rf) * 100, 2),
            "precision": round(classification_report(y, y_pred_rf, output_dict=True)["1"]["precision"], 2),
            "recall": round(classification_report(y, y_pred_rf, output_dict=True)["1"]["recall"], 2),
            "f1_score": round(f1_score(y, y_pred_rf), 2),
        }

        # ✅ XGBoost
        try:
            X_xgb = X[xgb_model.feature_names_in_]
            y_proba_xgb = xgb_model.predict_proba(X_xgb)[:, 1]
            y_pred_xgb = (y_proba_xgb >= THRESHOLDS["xgboost"]).astype(int)
            metrics["xgboost"] = {
                "accuracy": round(accuracy_score(y, y_pred_xgb) * 100, 2),
                "precision": round(classification_report(y, y_pred_xgb, output_dict=True)["1"]["precision"], 2),
                "recall": round(classification_report(y, y_pred_xgb, output_dict=True)["1"]["recall"], 2),
                "f1_score": round(f1_score(y, y_pred_xgb), 2),
            }
        except Exception as e:
            logging.warning(f"⚠️ Impossible de calculer les métriques pour XGBoost : {e}")

        # ✅ LightGBM
        try:
            X_lgbm = X[lgbm_model.feature_name_]
            y_proba_lgbm = lgbm_model.predict_proba(X_lgbm)[:, 1]
            y_pred_lgbm = (y_proba_lgbm >= THRESHOLDS["lightgbm"]).astype(int)
            metrics["lightgbm"] = {
                "accuracy": round(accuracy_score(y, y_pred_lgbm) * 100, 2),
                "precision": round(classification_report(y, y_pred_lgbm, output_dict=True)["1"]["precision"], 2),
                "recall": round(classification_report(y, y_pred_lgbm, output_dict=True)["1"]["recall"], 2),
                "f1_score": round(f1_score(y, y_pred_lgbm), 2),
            }
        except Exception as e:
            logging.warning(f"⚠️ Impossible de calculer les métriques pour LightGBM : {e}")

        return jsonify(metrics)

    except Exception as e:
        logging.error(f"❌ Erreur globale dans /metrics : {e}")
        return jsonify({'error': str(e)}), 500


# Route pour télécharger un rapport CSV des transactions
@app.route('/download-report', methods=['GET'])
def download_report():
    try:
        transactions = Transaction.query.all()
        data = [t.to_dict() for t in transactions]
        df = pd.DataFrame(data)

        expected_columns = ['id', 'amount', 'transaction_ratio', 'log_amount',
                            'origin_mod_destination', 'transaction_type',
                            'origin_id', 'destination_id', 'prediction',
                            'probability', 'date']
        columns_to_use = [col for col in expected_columns if col in df.columns]
        df = df[columns_to_use]

        report_path = 'transactions_report.csv'
        df.to_csv(report_path, index=False)

        return send_file(report_path, as_attachment=True)
    except Exception as e:
        logging.error(f"❌ Erreur dans /download-report : {e}")
        return jsonify({'error': 'Erreur lors de la génération du rapport.'}), 500
        
        # Route pour supprimer le rapport

@app.route('/delete-transactions', methods=['DELETE'])
def delete_transactions():
    conn = sqlite3.connect('instance/transactions.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM transactions")
    conn.commit()
    conn.close()
    return jsonify({"message": "Historique supprimé avec succès."}), 200


# 🔐 Route pour récupérer les utilisateurs (simulés)
@app.route('/users', methods=['GET'])
def get_users():
    return jsonify([
        {"email": "elvis.luaba10@e-uvt.ro", "role": "admin"},
        {"email": "user@gmail.com", "role": "user"}
    ]), 200

# 📁 Route pour récupérer toutes les transactions (accès admin)
@app.route('/admin/transactions', methods=['GET'])
def admin_transactions():
    try:
        transactions = Transaction.query.order_by(Transaction.date.desc()).all()
        results = [t.to_dict() for t in transactions]
        return jsonify(results), 200
    except Exception as e:
        logging.error(f"❌ Erreur dans /admin/transactions : {e}")
        return jsonify({'error': 'Erreur lors de la récupération des transactions'}), 500

# ❌ Route pour supprimer une transaction par ID
@app.route('/admin/transactions/<int:transaction_id>', methods=['DELETE'])
def delete_transaction(transaction_id):
    try:
        transaction = Transaction.query.get(transaction_id)
        if not transaction:
            return jsonify({'error': 'Transaction non trouvée'}), 404

        db.session.delete(transaction)
        db.session.commit()
        logging.info(f"✅ Transaction supprimée : ID {transaction_id}")
        return jsonify({'message': 'Transaction supprimée'}), 200
    except Exception as e:
        logging.error(f"❌ Erreur lors de la suppression : {e}")
        return jsonify({'error': 'Erreur lors de la suppression'}), 500

# 📄 Route pour simuler la lecture des logs système (fichier .log)
@app.route('/logs', methods=['GET'])
def get_logs():
    try:
        log_file_path = "app.log"  # Change si tu as un autre fichier de log
        if not os.path.exists(log_file_path):
            return jsonify({'logs': ["Aucun log disponible."]})
        with open(log_file_path, "r") as f:
            lines = f.readlines()[-100:]  # dernières 100 lignes
        return jsonify({'logs': lines})
    except Exception as e:
        logging.error(f"❌ Erreur dans /logs : {e}")
        return jsonify({'error': 'Erreur lors de la lecture des logs'}), 500

# ⚙️ Route pour configurer les seuils de détection
@app.route('/config/threshold', methods=['POST'])
def update_threshold():
    try:
        data = request.json
        new_threshold = float(data.get("threshold", 0.5))

        # Pour l'instant, juste logger. À améliorer avec un fichier config persistant si nécessaire.

        logging.info(f"🔧 Seuil de détection mis à jour : {new_threshold}")
        return jsonify({"message": "Seuil mis à jour", "threshold": new_threshold}), 200
    except Exception as e:
        logging.error(f"❌ Erreur dans /config/threshold : {e}")
        return jsonify({'error': 'Erreur lors de la mise à jour du seuil'}), 500
    
@app.route('/admin/set-threshold', methods=['POST'])
def set_threshold():
    global FRAUD_THRESHOLD
    try:
        data = request.get_json()
        new_threshold = float(data.get("threshold"))
        if 0 <= new_threshold <= 1:
            FRAUD_THRESHOLD = new_threshold
            logging.info(f"🛠️ Seuil mis à jour : {FRAUD_THRESHOLD}")
            return jsonify({"message": "Seuil mis à jour", "threshold": FRAUD_THRESHOLD}), 200
        else:
            return jsonify({"error": "Le seuil doit être entre 0 et 1"}), 400
    except Exception as e:
        logging.error(f"❌ Erreur lors de la mise à jour du seuil : {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/admin/logs", methods=["GET"])
def download_logs():
    try:
        log_path = os.path.join("instance", "logs.txt")
        if os.path.exists(log_path):
            return send_file(log_path, as_attachment=True)
        else:
            return jsonify({"error": "Fichier de logs introuvable."}), 404
    except Exception as e:
        logging.error(f"❌ Erreur lors du téléchargement des logs : {e}")
        return jsonify({"error": str(e)}), 500


import os
from flask import jsonify

@app.route('/admin/logs/view', methods=['GET'])
def view_logs():
    try:
        logs_path = os.path.join(app.instance_path, 'logs.txt')
        if not os.path.exists(logs_path):
            return jsonify({'logs': "Fichier de logs non trouvé."}), 404

        with open(logs_path, 'r', encoding='utf-8', errors='ignore') as log_file:
            logs_content = log_file.read()

        return jsonify({'logs': logs_content})

    except Exception as e:
        return jsonify({'logs': f"Erreur lors de la lecture du fichier : {str(e)}"}), 500

    
# Lancer l'application
if __name__ == '__main__':
    with app.app_context():
        db.create_all()  # ⚠️ Plus de suppression de table, elle est seulement créée si elle n'existe pas.
        logging.info("✅ Base de données prête (aucune suppression des tables).")

    app.run(debug=False, host='0.0.0.0', port=5000)

