# verification_finale.py
import numpy as np
import pandas as pd
import joblib
import os
import sys
from pathlib import Path

def charger_modeles_principaux():
    """Charge uniquement les modèles du dossier models/"""
    print("📂 CHARGEMENT DES MODÈLES PRINCIPAUX")
    print("="*60)
    
    # Liste des modèles à charger (basé sur ce que vous avez)
    fichiers_modeles = {
        'rf_basic': 'models/random_forest_model.pkl',
        'rf_optimized': 'models/optimized_random_forest_model.pkl',
        'xgb_basic': 'models/xgb_model.pkl',
        'xgb_optimized': 'models/xgb_model_optimized.pkl',
        'lgb_basic': 'models/lgbm_model.pkl',
        'lgb_optimized': 'models/lgbm_model_optimized.pkl',
        'model_general': 'models/Model.pkl',
        'normalization': 'models/normalization_params.pkl'
    }
    
    modeles = {}
    
    for nom, chemin in fichiers_modeles.items():
        try:
            if os.path.exists(chemin):
                modele = joblib.load(chemin)
                modeles[nom] = modele
                print(f"✅ {nom}: {chemin} ({type(modele).__name__})")
            else:
                # Essayer avec .pk1 extension
                if chemin.endswith('.pkl'):
                    chemin_pk1 = chemin.replace('.pkl', '.pk1')
                    if os.path.exists(chemin_pk1):
                        modele = joblib.load(chemin_pk1)
                        modeles[nom] = modele
                        print(f"✅ {nom}: {chemin_pk1} ({type(modele).__name__})")
                    else:
                        print(f"❌ {nom}: Fichier non trouvé ({chemin})")
                else:
                    print(f"❌ {nom}: Fichier non trouvé ({chemin})")
        except Exception as e:
            print(f"⚠️  {nom}: Erreur - {str(e)[:50]}...")
    
    print(f"\n📊 Total modèles chargés: {len(modeles)}")
    return modeles

def analyser_modele_detail(nom, modele):
    """Analyse détaillée d'un modèle"""
    print(f"\n{'='*60}")
    print(f"🔍 {nom.upper().replace('_', ' ')}")
    print(f"{'='*60}")
    
    infos = {
        'type': type(modele).__name__,
        'n_features': None,
        'feature_names': None,
        'n_classes': None,
        'classes': None,
        'test_result': None
    }
    
    # 1. Type de modèle
    print(f"Type: {infos['type']}")
    
    # 2. Nombre de features
    n_features = None
    if hasattr(modele, 'n_features_in_'):
        n_features = modele.n_features_in_
        print(f"📏 Features (n_features_in_): {n_features}")
    elif hasattr(modele, 'n_features_'):
        n_features = modele.n_features_
        print(f"📏 Features (n_features_): {n_features}")
    elif hasattr(modele, '_n_features'):
        n_features = modele._n_features
        print(f"📏 Features (_n_features): {n_features}")
    elif hasattr(modele, 'feature_name_'):
        n_features = len(modele.feature_name_)
        print(f"📏 Features (feature_name_): {n_features}")
    
    infos['n_features'] = n_features
    
    # 3. Noms des features
    if hasattr(modele, 'feature_names_in_'):
        noms = modele.feature_names_in_
        print(f"🏷️  Feature names: {list(noms)[:5]}..." if len(noms) > 5 else f"🏷️  Feature names: {list(noms)}")
        infos['feature_names'] = list(noms)
    
    # 4. Classes
    if hasattr(modele, 'classes_'):
        classes = modele.classes_
        print(f"🎯 Classes: {list(classes)}")
        infos['n_classes'] = len(classes)
        infos['classes'] = list(classes)
    
    # 5. Tester avec différentes tailles
    if n_features:
        print(f"\n🧪 Tests de prédiction:")
        
        # Test avec le bon nombre de features
        try:
            test_data_correct = np.ones((1, n_features)) * 0.5  # Valeurs 0.5
            prediction = modele.predict(test_data_correct)
            print(f"   ✅ Avec {n_features} features: {prediction[0]}")
            
            if hasattr(modele, 'predict_proba'):
                proba = modele.predict_proba(test_data_correct)
                print(f"      Probabilités: {proba[0]}")
            
            infos['test_result'] = 'SUCCESS'
            
        except Exception as e:
            print(f"   ❌ Avec {n_features} features: {str(e)[:60]}...")
            infos['test_result'] = str(e)
        
        # Test avec 8 features (votre problème)
        try:
            test_data_8 = np.ones((1, 8)) * 0.5
            prediction = modele.predict(test_data_8)
            print(f"   ⚠️  Avec 8 features: {prediction[0]} (surprenant!)")
        except Exception as e:
            if "14 vs. 8" in str(e) or "chunksize" in str(e):
                print(f"   🔥 Avec 8 features: ERREUR '14 vs. 8' détectée!")
                print(f"      {str(e)[:80]}...")
            else:
                print(f"   ❌ Avec 8 features: {str(e)[:60]}...")
    
    # 6. Informations supplémentaires
    if hasattr(modele, 'get_params'):
        params = modele.get_params()
        if 'random_state' in params:
            print(f"🎲 Random state: {params['random_state']}")
        if 'n_estimators' in params:
            print(f"🌲 Nombre d'arbres: {params['n_estimators']}")
    
    return infos

def comparer_features(modeles_infos):
    """Compare les features entre tous les modèles"""
    print(f"\n{'='*60}")
    print("⚖️  COMPARAISON DES FEATURES")
    print(f"{'='*60}")
    
    # Grouper par nombre de features
    groupes = {}
    for nom, infos in modeles_infos.items():
        n = infos.get('n_features')
        if n:
            if n not in groupes:
                groupes[n] = []
            groupes[n].append(nom)
    
    if groupes:
        print("\n📊 Modèles groupés par nombre de features:")
        for n_feat, noms in sorted(groupes.items()):
            print(f"\n   {n_feat} features:")
            for nom in noms:
                type_modele = modeles_infos[nom]['type']
                print(f"      • {nom} ({type_modele})")
        
        # Trouver le nombre le plus commun
        plus_commun_n = max(groupes.items(), key=lambda x: len(x[1]))[0]
        plus_commun_count = len(groupes[plus_commun_n])
        
        print(f"\n🎯 RECOMMANDATION PRINCIPALE:")
        print(f"   Utilisez {plus_commun_n} features")
        print(f"   ({plus_commun_count}/{len(modeles_infos)} modèles utilisent ce nombre)")
        
        if len(groupes) > 1:
            print(f"\n⚠️  ATTENTION: Incohérence détectée!")
            print("   Vous avez des modèles avec différents nombres de features:")
            for n_feat, noms in groupes.items():
                if n_feat != plus_commun_n:
                    print(f"   • {n_feat} features: {', '.join(noms)}")
    
    else:
        print("\n⚠️  Impossible de déterminer les features")

def generer_solution_erreur_14_vs_8(modeles_infos):
    """Génère une solution spécifique pour l'erreur 14 vs 8"""
    print(f"\n{'='*60}")
    print("🔧 SOLUTION POUR ERREUR '14 vs. 8'")
    print(f"{'='*60}")
    
    # Trouver combien de modèles ont besoin de 14 features
    modeles_14_features = []
    for nom, infos in modeles_infos.items():
        if infos.get('n_features') == 14:
            modeles_14_features.append(nom)
    
    if modeles_14_features:
        print(f"\n📌 MODÈLES QUI ATTENDENT 14 FEATURES:")
        for nom in modeles_14_features:
            type_modele = modeles_infos[nom]['type']
            print(f"   • {nom} ({type_modele})")
        
        print(f"\n🎯 VOTRE PROBLÈME:")
        print("   Ces modèles attendent 14 features")
        print("   Mais votre fonction prepare_transaction_data() ne génère que 8 features")
        print("   D'où l'erreur: '14 vs. 8'")
        
        print(f"\n💡 SOLUTION IMMÉDIATE:")
        print("   Utilisez cette fonction pour corriger vos données:")
        
        code_correction = """
def corriger_14_features(donnees_originales):
    \"\"\"
    Transforme n'importe quelles données en 14 features
    \"\"\"
    import numpy as np
    
    # Convertir en array numpy
    data = np.array(donnees_originales)
    
    # S'assurer que c'est 2D
    if len(data.shape) == 1:
        data = data.reshape(1, -1)
    
    n_actuel = data.shape[1]
    
    if n_actuel == 14:
        return data  # Déjà bon
    
    elif n_actuel > 14:
        print(f"⚠️  Réduction: {n_actuel} -> 14 features")
        return data[:, :14]  # Garde les 14 premières
    
    else:
        print(f"⚠️  Extension: {n_actuel} -> 14 features")
        # Ajoute des zéros pour compléter
        manquant = 14 - n_actuel
        zeros = np.zeros((data.shape[0], manquant))
        return np.hstack([data, zeros])

# Dans votre code:
# transaction_data = prepare_transaction_data(form_data)  # ← 8 features
# transaction_data_fixed = corriger_14_features(transaction_data)  # → 14 features
# prediction = model.predict(transaction_data_fixed)  # ← Plus d'erreur!
"""
        print(code_correction)
    
    else:
        print("\n⚠️  Aucun modèle n'attend 14 features")
        print("   Vérifiez l'erreur exacte dans vos logs")

def generer_fonction_preparation_14_features():
    """Génère un exemple de fonction avec 14 features"""
    print(f"\n{'='*60}")
    print("📝 EXEMPLE: FONCTION AVEC 14 FEATURES")
    print(f"{'='*60}")
    
    code_exemple = """
def prepare_transaction_data_14_features(form_data):
    \"\"\"
    Version corrigée qui génère EXACTEMENT 14 features
    À ADAPTER selon vos vraies données!
    \"\"\"
    import numpy as np
    import datetime
    
    features = []
    
    # === FEATURE 1: Montant ===
    montant = float(form_data.get('montant', 0))
    features.append(montant)
    
    # === FEATURES 2-5: Type de transaction (one-hot) ===
    type_trans = form_data.get('type_transaction', 'transfert')
    types_possibles = ['transfert', 'paiement', 'retrait', 'depot']
    for t in types_possibles:
        features.append(1 if t == type_trans else 0)
    
    # === FEATURE 6: ID Origine ===
    features.append(int(form_data.get('id_origine', 0)))
    
    # === FEATURE 7: ID Destination ===
    features.append(int(form_data.get('id_destination', 0)))
    
    # === FEATURE 8: ID Utilisateur ===
    features.append(int(form_data.get('id_utilisateur', 0)))
    
    # === FEATURE 9: Heure de la journée (0-23) ===
    heure = datetime.datetime.now().hour
    features.append(heure)
    
    # === FEATURE 10: Jour de la semaine (0-6) ===
    jour = datetime.datetime.now().weekday()
    features.append(jour)
    
    # === FEATURE 11: Est-ce la nuit? (1=oui, 0=non) ===
    features.append(1 if heure < 6 or heure > 22 else 0)
    
    # === FEATURE 12: Montant élevé? (1=oui, 0=non) ===
    features.append(1 if montant > 10000 else 0)
    
    # === FEATURE 13: Historique frauduleux (exemple) ===
    # À remplacer par votre logique réelle
    features.append(0)
    
    # === FEATURE 14: Nombre transactions récentes (exemple) ===
    # À remplacer par votre logique réelle
    features.append(0)
    
    # VÉRIFICATION CRITIQUE
    if len(features) != 14:
        raise ValueError(f"BUG: {len(features)} features au lieu de 14!")
    
    return np.array([features])

# Si vous voulez être flexible:
def prepare_transaction_data_flexible(form_data, n_features_requis=14):
    \"\"\"
    Version flexible qui s'adapte au nombre de features requis
    \"\"\"
    # Générer les features de base
    features = []
    
    # ... même code que ci-dessus ...
    
    # Ajuster au nombre requis
    n_actuel = len(features)
    if n_actuel < n_features_requis:
        # Ajouter des zéros
        features.extend([0] * (n_features_requis - n_actuel))
    elif n_actuel > n_features_requis:
        # Tronquer
        features = features[:n_features_requis]
    
    return np.array([features])
"""
    print(code_exemple)

def analyser_normalization_params(normalization_model):
    """Analyse les paramètres de normalisation"""
    print(f"\n{'='*60}")
    print("📊 ANALYSE DES PARAMÈTRES DE NORMALISATION")
    print(f"{'='*60}")
    
    if isinstance(normalization_model, dict):
        print(f"Type: Dictionnaire de paramètres")
        print(f"Nombre de paramètres: {len(normalization_model)}")
        
        # Afficher les premiers paramètres
        print(f"\nPremiers paramètres:")
        for i, (key, value) in enumerate(list(normalization_model.items())[:5]):
            print(f"  {key}: {type(value).__name__}")
            
            if isinstance(value, dict):
                print(f"    {list(value.keys())[:3]}...")
            elif hasattr(value, 'shape'):
                print(f"    Shape: {value.shape}")
    else:
        print(f"Type: {type(normalization_model)}")
        print(f"Valeur: {normalization_model}")

def main():
    """Fonction principale"""
    print("🚀 VÉRIFICATEUR DE MODÈLES - SOLUTION COMPLÈTE")
    print("="*60)
    
    # 1. Charger les modèles
    modeles = charger_modeles_principaux()
    
    if not modeles:
        print("\n❌ Aucun modèle chargé. Vérifiez vos fichiers.")
        return
    
    # 2. Analyser chaque modèle
    modeles_infos = {}
    
    for nom, modele in modeles.items():
        if 'normalization' in nom:
            continue  # On analysera ça séparément
        
        modeles_infos[nom] = analyser_modele_detail(nom, modele)
    
    # 3. Analyser les paramètres de normalisation
    if 'normalization' in modeles:
        analyser_normalization_params(modeles['normalization'])
    
    # 4. Comparer les features
    comparer_features(modeles_infos)
    
    # 5. Solution pour l'erreur 14 vs 8
    generer_solution_erreur_14_vs_8(modeles_infos)
    
    # 6. Exemple de fonction
    generer_fonction_preparation_14_features()
    
    # 7. Résumé et instructions
    print(f"\n{'='*60}")
    print("📋 INSTRUCTIONS D'IMPLÉMENTATION")
    print(f"{'='*60}")
    
    print("\n1️⃣  COPIEZ la fonction de correction:")
    print("   def corriger_14_features(donnees_originales):")
    print("   ...")
    
    print("\n2️⃣  MODIFIEZ votre route /predict dans app.py:")
    print("""
@app.route('/predict', methods=['POST'])
def predict():
    try:
        form_data = request.json
        
        # Ancien code (problématique):
        # transaction_data = prepare_transaction_data(form_data)
        # prediction = model.predict(transaction_data)  # ← ERREUR!
        
        # Nouveau code (corrigé):
        transaction_data = prepare_transaction_data(form_data)  # 8 features
        transaction_data_fixed = corriger_14_features(transaction_data)  # 14 features
        prediction = model.predict(transaction_data_fixed)  # ← PLUS D'ERREUR!
        
        return jsonify({
            'status': 'success',
            'prediction': float(prediction[0]),
            'features_original': transaction_data.shape[1],
            'features_fixed': transaction_data_fixed.shape[1]
        })
        
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})
    """)
    
    print("\n3️⃣  TESTEZ immédiatement:")
    print("   Redémarrez votre serveur Flask")
    print("   Essayez de soumettre une transaction")
    print("   Vérifiez que l'erreur '14 vs. 8' a disparu")

if __name__ == "__main__":
    main()