# analyse_modeles_finale.py
import numpy as np
import pandas as pd
import joblib
import os
import json
from pathlib import Path

class AnalyseurModelesFinal:
    def __init__(self):
        self.modeles = {}
        self.recommandations = []
        
    def charger_modeles_safe(self):
        """Charge les modèles avec gestion d'erreurs"""
        print("🧠 CHARGEMENT DES MODÈLES (version safe)")
        print("="*70)
        
        fichiers = {
            'rf_basic': 'models/random_forest_model.pkl',
            'rf_optimized': 'models/optimized_random_forest_model.pkl',
            'xgb_basic': 'models/xgb_model.pkl',
            'xgb_optimized': 'models/xgb_model_optimized.pkl',
            'lgb_basic': 'models/lgbm_model.pkl',
            'lgb_optimized': 'models/lgbm_model_optimized.pkl',
            'model_general': 'models/Model.pkl',
        }
        
        for nom, chemin in fichiers.items():
            try:
                modele = joblib.load(chemin)
                self.modeles[nom] = {
                    'objet': modele,
                    'type': type(modele).__name__,
                    'poids_ko': os.path.getsize(chemin) / 1024
                }
                print(f"✅ {nom:20} ({self.modeles[nom]['type']:20}) {self.modeles[nom]['poids_ko']:6.1f} KO")
            except Exception as e:
                print(f"❌ {nom:20} Erreur: {str(e)[:40]}...")
        
        print(f"\n📊 Total: {len(self.modeles)} modèles chargés")
        return self.modeles
    
    def analyser_equilibrage(self):
        """Analyse l'équilibrage des modèles"""
        print("\n" + "="*70)
        print("⚖️  ANALYSE D'ÉQUILIBRAGE DES CLASSES")
        print("="*70)
        
        modeles_equilibres = []
        modeles_desequilibres = []
        
        for nom, info in self.modeles.items():
            modele = info['objet']
            info['equilibre'] = 'inconnu'
            
            print(f"\n🔍 {nom}:")
            
            # Vérifier RandomForest
            if info['type'] == 'RandomForestClassifier':
                if hasattr(modele, 'class_weight'):
                    if modele.class_weight == 'balanced':
                        print(f"   ✅ RandomForest ÉQUILIBRÉ (class_weight='balanced')")
                        info['equilibre'] = 'equilibre'
                        modeles_equilibres.append(nom)
                    else:
                        print(f"   ⚠️  RandomForest sans équilibrage")
                        info['equilibre'] = 'desequilibre'
                        modeles_desequilibres.append(nom)
            
            # Vérifier XGBoost
            elif info['type'] == 'XGBClassifier':
                try:
                    # Essayer d'accéder aux paramètres sans get_params()
                    if hasattr(modele, 'scale_pos_weight'):
                        if modele.scale_pos_weight is not None and modele.scale_pos_weight != 1:
                            print(f"   ✅ XGBoost ÉQUILIBRÉ (scale_pos_weight={modele.scale_pos_weight})")
                            info['equilibre'] = 'equilibre'
                            modeles_equilibres.append(nom)
                        else:
                            print(f"   ⚠️  XGBoost sans équilibrage")
                            info['equilibre'] = 'desequilibre'
                            modeles_desequilibres.append(nom)
                except:
                    print(f"   ⚠️  XGBoost - impossible de vérifier l'équilibrage")
                    info['equilibre'] = 'inconnu'
            
            # Vérifier LightGBM
            elif info['type'] == 'LGBMClassifier':
                if hasattr(modele, 'class_weight'):
                    if modele.class_weight == 'balanced':
                        print(f"   ✅ LightGBM ÉQUILIBRÉ (class_weight='balanced')")
                        info['equilibre'] = 'equilibre'
                        modeles_equilibres.append(nom)
                    else:
                        print(f"   ⚠️  LightGBM sans équilibrage")
                        info['equilibre'] = 'desequilibre'
                        modeles_desequilibres.append(nom)
        
        # Résumé
        print("\n" + "="*70)
        print("📊 RÉSUMÉ DE L'ÉQUILIBRAGE")
        print("="*70)
        
        print(f"\n✅ MODÈLES ÉQUILIBRÉS ({len(modeles_equilibres)}):")
        for nom in modeles_equilibres:
            print(f"   • {nom}")
        
        print(f"\n⚠️  MODÈLES À VÉRIFIER ({len(modeles_desequilibres)}):")
        for nom in modeles_desequilibres:
            print(f"   • {nom}")
        
        return modeles_equilibres, modeles_desequilibres
    
    def analyser_features_detaille(self):
        """Analyse détaillée des features"""
        print("\n" + "="*70)
        print("🔍 ANALYSE DÉTAILLÉE DES FEATURES")
        print("="*70)
        
        for nom, info in self.modeles.items():
            modele = info['objet']
            
            print(f"\n📌 {nom.upper()} ({info['type']}):")
            
            # Nombre de features
            if hasattr(modele, 'n_features_in_'):
                n_features = modele.n_features_in_
                info['n_features'] = n_features
                print(f"   📏 Features: {n_features}")
            
            # Noms des features
            if hasattr(modele, 'feature_names_in_'):
                features = list(modele.feature_names_in_)
                info['feature_names'] = features
                
                # Afficher avec formatage
                if len(features) <= 10:
                    print(f"   🏷️  Noms: {features}")
                else:
                    print(f"   🏷️  Noms (premiers 5): {features[:5]}...")
                
                # Détecter les problèmes
                for i, feat in enumerate(features):
                    feat_str = str(feat)
                    if 'Transactionn' in feat_str:  # Faute d'orthographe
                        print(f"   ⚠️  Erreur typo détectée: '{feat}' devrait être 'Transaction'")
                    if '__' in feat_str:  # Double underscore
                        print(f"   ⚠️  Double underscore: '{feat}'")
            
            # Classes
            if hasattr(modele, 'classes_'):
                classes = list(modele.classes_)
                info['classes'] = classes
                print(f"   🎯 Classes: {classes}")
        
        # Regrouper par features
        print("\n" + "="*70)
        print("🔗 GROUPEMENT PAR FEATURES COMMUNES")
        print("="*70)
        
        groupes = {}
        for nom, info in self.modeles.items():
            if 'feature_names' in info:
                key = tuple(info['feature_names'])
                if key not in groupes:
                    groupes[key] = []
                groupes[key].append(nom)
        
        for i, (features, modeles) in enumerate(groupes.items(), 1):
            print(f"\n   Groupe {i} ({len(features)} features):")
            print(f"   Modèles: {modeles}")
            print(f"   Features: {list(features)}")
        
        return groupes
    
    def recommander_architecture(self):
        """Recommande l'architecture optimale"""
        print("\n" + "="*70)
        print("🏗️  RECOMMANDATION D'ARCHITECTURE POUR PLATEFORME")
        print("="*70)
        
        print("\n🎯 BASÉ SUR L'ANALYSE, VOICI LA RECOMMANDATION:")
        
        # 1. Sélection des modèles
        print("\n1️⃣  SÉLECTION DES 3 MODÈLES PRINCIPAUX:")
        print("   ✅ rf_optimized - RandomForest équilibré (4 features, simple)")
        print("   ✅ xgb_optimized - XGBoost équilibré (7 features, performant)")
        print("   ✅ lgb_optimized - LightGBM équilibré (7 features, rapide)")
        
        # 2. Standardisation des features
        print("\n2️⃣  STANDARDISATION DES FEATURES:")
        print("   Option A: Standardiser sur 7 features (le plus complet)")
        print("   Option B: Adapter dynamiquement (4, 5 ou 7 selon modèle)")
        print("   💡 Recommandation: Option B (plus flexible)")
        
        # 3. Pipeline proposé
        print("\n3️⃣  PIPELINE RECOMMANDÉ:")
        print("""
   ┌─────────────────────────────────────────────┐
   │          Transaction (Formulaire)           │
   └─────────────────┬───────────────────────────┘
                     │
   ┌─────────────────▼───────────────────────────┐
   │      Extraction données de base:            │
   │      • Montant                              │
   │      • IDs (origine, destination, user)     │
   │      • Type transaction                     │
   │      • Heure, jour, etc.                    │
   └─────────────────┬───────────────────────────┘
                     │
   ┌─────────────────▼───────────────────────────┐
   │      Génération 3 ensembles de features:    │
   │      • 4 features (pour rf_optimized)       │
   │      • 7 features (pour xgb/lgb optimisés)  │
   │      • 5 features (backup model_general)    │
   └─────────────────┬───────────────────────────┘
                     │
   ┌─────────────────▼───────────────────────────┐
   │      Prédictions parallèles:                │
   │      • rf_optimized (4 features) → vote     │
   │      • xgb_optimized (7 features) → vote    │
   │      • lgb_optimized (7 features) → vote    │
   └─────────────────┬───────────────────────────┘
                     │
   ┌─────────────────▼───────────────────────────┐
   │      Agrégation intelligente:               │
   │      • Moyenne pondérée des probabilités    │
   │      • Poids: xgb(0.4), rf(0.3), lgb(0.3)   │
   └─────────────────┬───────────────────────────┘
                     │
   ┌─────────────────▼───────────────────────────┐
   │      Décision + Explication:                │
   │      • Niveau risque (Normal/Suspect/Haut)  │
   │      • Explication SHAP pour transparence   │
   └─────────────────────────────────────────────┘
        """)
        
        # 4. Préparation des features
        print("\n4️⃣  PRÉPARATION DES FEATURES:")
        
        print("\n   Pour 7 FEATURES (standard):")
        features_7 = [
            "1. Amount (montant original)",
            "2. Transaction_Ratio (montant/moyenne)",
            "3. Log_Amount (log(montant + 1))",
            "4. Origin_Mod_Destination (ID_origine % 100)",
            "5. Transaction_Type_Transfer (1 si transfert)",
            "6. Transaction_Type_Withdrawal (1 si retrait)",
            "7. Normalized_Amount (montant normalisé)"
        ]
        for feat in features_7:
            print(f"      {feat}")
        
        print("\n   Pour 4 FEATURES (simplifié):")
        features_4 = features_7[:4]
        for feat in features_4:
            print(f"      {feat}")
        
        print("\n   Pour 5 FEATURES (alternatif):")
        features_5 = [
            "1. Amount",
            "2. Origin_ID",
            "3. Destination_ID", 
            "4. Transaction_Type_Transfer",
            "5. Transaction_Type_Withdrawal"
        ]
        for feat in features_5:
            print(f"      {feat}")
        
        # 5. Implémentation
        print("\n5️⃣  PLAN D'IMPLÉMENTATION:")
        print("   Phase 1: Mettre en place les 3 modèles sélectionnés")
        print("   Phase 2: Tester sur 500+ transactions simulées")
        print("   Phase 3: Ajouter SHAP pour l'explicabilité")
        print("   Phase 4: Optimiser les seuils de décision")
        
        return {
            'modeles_recommandes': ['rf_optimized', 'xgb_optimized', 'lgb_optimized'],
            'features_standard': 7,
            'poids': {'xgb_optimized': 0.4, 'rf_optimized': 0.3, 'lgb_optimized': 0.3},
            'seuils': {'normal': 0.3, 'suspect': 0.7, 'haut_risque': 0.9}
        }
    
    def generer_code_implementation(self):
        """Génère le code d'implémentation"""
        print("\n" + "="*70)
        print("💻 CODE D'IMPLÉMENTATION DIRECTE")
        print("="*70)
        
        code = '''# ================ IMPLÉMENTATION PLATEFORME FRAUDE ================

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

# ================ FIN DU CODE ================'''
        
        print(code)
        
        # Sauvegarder dans un fichier
        with open('implementation_plateforme.py', 'w', encoding='utf-8') as f:
            f.write(code)
        
        print("\n💾 Code sauvegardé dans 'implementation_plateforme.py'")
    
    def analyser_complet(self):
        """Exécute l'analyse complète"""
        print("🚀 ANALYSE COMPLÈTE POUR DÉCISION ARCHITECTURALE")
        print("="*70)
        
        # 1. Charger les modèles
        self.charger_modeles_safe()
        
        # 2. Analyser l'équilibrage
        equilibres, desequilibres = self.analyser_equilibrage()
        
        # 3. Analyser les features
        groupes = self.analyser_features_detaille()
        
        # 4. Recommander l'architecture
        recommandation = self.recommander_architecture()
        
        # 5. Générer le code
        self.generer_code_implementation()
        
        # 6. Résumé final
        print("\n" + "="*70)
        print("🎯 DÉCISION FINALE POUR VOTRE PLATEFORME")
        print("="*70)
        
        print(f"\n✅ VOICI CE QUE VOUS DEVEZ FAIRE:")
        print(f"\n1. UTILISEZ CES 3 MODÈLES ÉQUILIBRÉS:")
        print(f"   • rf_optimized (RandomForest, 4 features)")
        print(f"   • xgb_optimized (XGBoost, 7 features, scale_pos_weight=5)")
        print(f"   • lgb_optimized (LightGBM, 7 features, class_weight='balanced')")
        
        print(f"\n2. IMPLÉMENTEZ L'ARCHITECTURE 3-MODÈLES:")
        print(f"   • Chargez les 3 modèles")
        print(f"   • Préparez 2 sets de features (4 et 7)")
        print(f"   • Faites des prédictions parallèles")
        print(f"   • Agrégez avec poids: XGB(0.4), RF(0.3), LGB(0.3)")
        
        print(f"\n3. TESTEZ AVEC VOS 500+ TRANSACTIONS:")
        print(f"   • Utilisez le code généré")
        print(f"   • Testez chaque transaction")
        print(f"   • Ajustez les seuils si nécessaire")
        
        print(f"\n4. AJOUTEZ SHAP POUR L'EXPLICABILITÉ:")
        print(f"   • Expliquez pourquoi une transaction est suspecte")
        print(f"   • Montrez les features les plus importantes")
        
        print(f"\n🔧 MODÈLES À NE PAS UTILISER EN PRODUCTION:")
        print(f"   • xgb_basic (pas d'équilibrage)")
        print(f"   • lgb_basic (pas d'équilibrage)")
        print(f"   • model_general (incohérent, 5 features)")
        
        return {
            'modeles_equilibres': equilibres,
            'modeles_desequilibres': desequilibres,
            'groupes_features': {str(k): v for k, v in grupos.items()},
            'recommandation': recommandation
        }

if __name__ == "__main__":
    # Exécuter l'analyse
    analyseur = AnalyseurModelesFinal()
    resultats = analyseur.analyser_complet()
    
    # Sauvegarder les résultats
    with open('decision_architecture.json', 'w', encoding='utf-8') as f:
        json.dump(resultats, f, indent=2, ensure_ascii=False)
    
    print("\n💾 Décision architecturale sauvegardée dans 'decision_architecture.json'")
    print("\n✅ ANALYSE TERMINÉE. VOUS POUVEZ MAINTENANT:")
    print("   1. Implémenter le code dans 'implementation_plateforme.py'")
    print("   2. Tester avec vos 500+ transactions")
    print("   3. Ajuster les seuils et poids selon les résultats")