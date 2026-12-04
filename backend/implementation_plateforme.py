# ================ IMPLÉMENTATION PLATEFORME FRAUDE ================

import numpy as np
import joblib
from flask import Flask, request, jsonify

app = Flask(__name__)

# 1. CHARGER LES MODÈLES SÉLECTIONNÉS
try:
    model_rf = joblib.load('models/optimized_random_forest_model.pkl')      # 4 features
    model_xgb = joblib.load('models/xgb_model_optimized.pkl')               # 7 features  
    model_lgb = joblib.load('models/lgbm_model_optimized.pkl')              # 7 features
    print("✅ Modèles chargés avec succès")
except Exception as e:
    print(f"❌ Erreur chargement modèles: {e}")
    exit(1)

# 2. FONCTIONS DE PRÉPARATION DES FEATURES
def preparer_features_7(form_data):
    """Prépare 7 features pour XGBoost et LightGBM"""
    montant = float(form_data.get('montant', 0))
    id_origine = int(form_data.get('id_origine', 0))
    id_destination = int(form_data.get('id_destination', 0))
    type_trans = form_data.get('type_transaction', 'transfert')
    
    return np.array([[
        montant,                                    # 1. Amount
        montant / 1000.0 if montant > 0 else 0,     # 2. Transaction_Ratio
        np.log(montant + 1) if montant > 0 else 0,  # 3. Log_Amount
        id_origine % 100 if id_origine > 0 else 0,  # 4. Origin_Mod_Destination
        1 if type_trans == 'transfert' else 0,      # 5. Transaction_Type_Transfer
        1 if type_trans == 'retrait' else 0,        # 6. Transaction_Type_Withdrawal
        montant / 10000.0                           # 7. Normalized_Amount
    ]])

def preparer_features_4(form_data):
    """Prépare 4 features pour RandomForest optimisé"""
    montant = float(form_data.get('montant', 0))
    id_origine = int(form_data.get('id_origine', 0))
    
    return np.array([[
        montant,                                    # 1. Amount
        montant / 1000.0 if montant > 0 else 0,     # 2. Transaction_Ratio
        np.log(montant + 1) if montant > 0 else 0,  # 3. Log_Amount
        id_origine % 100 if id_origine > 0 else 0,  # 4. Origin_Mod_Destination
    ]])

# 3. ROUTE PRINCIPALE
@app.route('/detect_fraud', methods=['POST'])
def detect_fraud():
    try:
        # Récupérer les données
        form_data = request.json
        
        # Vérifier les données requises
        required = ['montant', 'id_origine', 'id_destination', 'type_transaction']
        for field in required:
            if field not in form_data:
                return jsonify({
                    'error': f'Champ manquant: {field}',
                    'required_fields': required
                }), 400
        
        # Préparer les features
        features_7 = preparer_features_7(form_data)
        features_4 = preparer_features_4(form_data)
        
        # Prédictions individuelles
        predictions = {}
        
        # RandomForest (4 features)
        pred_rf = model_rf.predict(features_4)[0]
        proba_rf = model_rf.predict_proba(features_4)[0][1]
        predictions['random_forest'] = {
            'prediction': int(pred_rf),
            'probability': float(proba_rf),
            'risk': 'FRAUDE' if pred_rf == 1 else 'NORMAL'
        }
        
        # XGBoost (7 features)
        pred_xgb = model_xgb.predict(features_7)[0]
        proba_xgb = model_xgb.predict_proba(features_7)[0][1]
        predictions['xgboost'] = {
            'prediction': int(pred_xgb),
            'probability': float(proba_xgb),
            'risk': 'FRAUDE' if pred_xgb == 1 else 'NORMAL'
        }
        
        # LightGBM (7 features)
        pred_lgb = model_lgb.predict(features_7)[0]
        proba_lgb = model_lgb.predict_proba(features_7)[0][1]
        predictions['lightgbm'] = {
            'prediction': int(pred_lgb),
            'probability': float(proba_lgb),
            'risk': 'FRAUDE' if pred_lgb == 1 else 'NORMAL'
        }
        
        # Décision finale (moyenne pondérée)
        poids = {'xgboost': 0.4, 'random_forest': 0.3, 'lightgbm': 0.3}
        proba_moyenne = (
            proba_xgb * poids['xgboost'] +
            proba_rf * poids['random_forest'] +
            proba_lgb * poids['lightgbm']
        )
        
        # Déterminer le niveau de risque
        if proba_moyenne > 0.7:
            final_risk = 'HAUT RISQUE'
            action = 'BLOQUER'
            color = 'red'
        elif proba_moyenne > 0.3:
            final_risk = 'SUSPECT'
            action = 'SURVEILLER'
            color = 'orange'
        else:
            final_risk = 'NORMAL'
            action = 'AUTORISER'
            color = 'green'
        
        # Réponse
        return jsonify({
            'status': 'success',
            'final_decision': {
                'fraud_probability': float(proba_moyenne),
                'risk_level': final_risk,
                'recommended_action': action,
                'color': color
            },
            'model_predictions': predictions,
            'features_used': {
                'random_forest': 4,
                'xgboost': 7,
                'lightgbm': 7
            },
            'weights_applied': poids
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

# 4. ROUTE DE DIAGNOSTIC
@app.route('/model_info', methods=['GET'])
def model_info():
    """Retourne des informations sur les modèles"""
    info = {
        'models_loaded': {
            'random_forest': {
                'type': type(model_rf).__name__,
                'features': model_rf.n_features_in_ if hasattr(model_rf, 'n_features_in_') else 'unknown',
                'balanced': True  # class_weight='balanced'
            },
            'xgboost': {
                'type': type(model_xgb).__name__,
                'features': model_xgb.n_features_in_ if hasattr(model_xgb, 'n_features_in_') else 'unknown',
                'scale_pos_weight': 5  # gère le déséquilibre
            },
            'lightgbm': {
                'type': type(model_lgb).__name__,
                'features': model_lgb.n_features_in_ if hasattr(model_lgb, 'n_features_in_') else 'unknown',
                'balanced': True  # class_weight='balanced'
            }
        },
        'architecture': '3-model ensemble with weighted voting',
        'recommended_features': {
            '7_features': [
                'Amount', 'Transaction_Ratio', 'Log_Amount',
                'Origin_Mod_Destination', 'Transaction_Type_Transfer',
                'Transaction_Type_Withdrawal', 'Normalized_Amount'
            ],
            '4_features': [
                'Amount', 'Transaction_Ratio', 'Log_Amount', 'Origin_Mod_Destination'
            ]
        }
    }
    return jsonify(info)

if __name__ == '__main__':
    print("🚀 Serveur de détection de fraude démarré sur http://127.0.0.1:5000")
    print("📌 Endpoints disponibles:")
    print("   POST /detect_fraud - Analyser une transaction")
    print("   GET /model_info - Informations sur les modèles")
    app.run(debug=True, port=5000)

# ================ FIN DU CODE ================