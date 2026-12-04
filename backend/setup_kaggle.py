# setup_kaggle.py - Script de configuration d'urgence
import os
import json
import subprocess  # ⬅️ AJOUTE CETTE LIGNE
from pathlib import Path

def setup_kaggle_manual():
    """Configuration manuelle de Kaggle"""
    kaggle_dir = Path.home() / ".kaggle"
    kaggle_dir.mkdir(exist_ok=True)
    
    print("🔐 CONFIGURATION MANUELLE KAGGLE")
    print("Suis ces étapes:")
    print("1. Va sur https://www.kaggle.com/")
    print("2. Clique sur ton profil → Settings")
    print("3. Scroll à 'API' → Create New API Token")
    print("4. Télécharge kaggle.json")
    print("5. Place le dans le dossier qui va s'ouvrir")
    
    # Ouvre le dossier
    os.startfile(str(kaggle_dir)) if os.name == 'nt' else subprocess.run(['open', kaggle_dir])
    
    input("Appuie sur Entrée quand kaggle.json est placé dans le dossier...")
    
    # Vérification
    kaggle_json = kaggle_dir / "kaggle.json"
    if kaggle_json.exists():
        print("✅ kaggle.json détecté!")
        # Set permissions (Linux/Mac)
        if os.name != 'nt':
            os.chmod(kaggle_json, 0o600)
        print("🎯 Configuration Kaggle terminée!")
        
        # 🆕 AJOUT : Message de confirmation et prochaine étape
        print("\n🚀 MAINTENANT RELANCE LE TÉLÉCHARGEMENT :")
        print("python download_power_datasets.py")
        
    else:
        print("❌ kaggle.json non trouvé!")

if __name__ == "__main__":
    setup_kaggle_manual()