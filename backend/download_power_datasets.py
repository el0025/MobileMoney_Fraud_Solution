#!/usr/bin/env python3
"""
🎯 POWER DATASETS DOWNLOADER - Téléchargement automatique des 3 datasets stratégiques
Auteur : Elvis
Date : 2024
"""

import os
import sys
import zipfile
import subprocess
import pandas as pd
from pathlib import Path


class PowerDatasetDownloader:
    def __init__(self):
        self.base_dir = Path("data")
        self.datasets = {
            'creditcard': {
                'id': 'mlg-ulb/creditcardfraud',
                'filename': 'creditcard.csv',
                'description': 'Fraudes cartes de crédit - Patterns traditionnels'
            },
            'synthetic_financial': {
                'id': 'ealaxi/paysim1',  # ← Version alternative
                'filename': 'PS_20174392719_1491204439457_log.csv', 
                'description': 'Transactions financières synthétiques - Fraudes complexes'
            },
            'behavioral': {
                'id': 'volodymyrgavrysh/fraud-detection-bank-dataset-20k-records-binary',
                'filename': 'fraud_detection_bank_dataset.csv',
                'description': 'Données comportementales bancaires - Analyse avancée'
            }
        }
        
    def setup_directories(self):
        """Crée la structure de dossiers"""
        print("📁 Création de la structure de dossiers...")
        self.base_dir.mkdir(exist_ok=True)
        for dataset_name in self.datasets.keys():
            (self.base_dir / dataset_name).mkdir(exist_ok=True)
        print("✅ Structure de dossiers créée!")
    
    def check_kaggle_installation(self):
        """Vérifie que Kaggle API est installé"""
        try:
            import kaggle
            print("✅ Kaggle API détecté")
            return True
        except ImportError:
            print("❌ Kaggle API non installé")
            print("📦 Installation de Kaggle API...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "kaggle"])
                print("✅ Kaggle API installé avec succès!")
                return True
            except Exception as e:
                print(f"❌ Échec installation Kaggle API: {e}")
                return False
    
    def check_kaggle_config(self):
        """Vérifie la configuration Kaggle"""
        kaggle_dir = Path.home() / ".kaggle"
        kaggle_json = kaggle_dir / "kaggle.json"
        
        if kaggle_json.exists():
            print("✅ Configuration Kaggle détectée")
            return True
        else:
            print("❌ Configuration Kaggle manquante")
            print("\n🔐 CONFIGURATION KAGGLE REQUISE:")
            print("1. Va sur https://www.kaggle.com/")
            print("2. Clique sur ton profil → Account")
            print("3. Scroll à 'API' → Create New API Token")
            print("4. Télécharge kaggle.json")
            print("5. Place le dans ~/.kaggle/kaggle.json")
            print("\nOu exécute cette commande après avoir téléchargé kaggle.json:")
            print("mkdir -p ~/.kaggle && mv kaggle.json ~/.kaggle/ && chmod 600 ~/.kaggle/kaggle.json")
            return False
    
    def download_dataset(self, dataset_name, dataset_info):
        """Télécharge un dataset spécifique"""
        print(f"\n📥 Téléchargement: {dataset_name}")
        print(f"   📝 {dataset_info['description']}")
        
        try:
            # Commande de téléchargement
            cmd = [
                "kaggle", "datasets", "download",
                "-d", dataset_info['id'],
                "-p", str(self.base_dir / dataset_name),
                "--force"
            ]
            
            subprocess.run(cmd, check=True)
            print(f"   ✅ Téléchargement réussi!")
            
            # Extraction automatique
            zip_path = self.base_dir / dataset_name / f"{dataset_info['id'].split('/')[1]}.zip"
            if zip_path.exists():
                self.extract_zip(zip_path, self.base_dir / dataset_name)
            
            return True
            
        except subprocess.CalledProcessError as e:
            print(f"   ❌ Erreur téléchargement: {e}")
            return False
        except Exception as e:
            print(f"   ❌ Erreur inattendue: {e}")
            return False
    
    def extract_zip(self, zip_path, extract_dir):
        """Extrait un fichier zip"""
        try:
            print(f"   📦 Extraction de {zip_path.name}...")
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            print("   ✅ Extraction réussie!")
            
            # Supprime le zip après extraction
            zip_path.unlink()
            
        except Exception as e:
            print(f"   ❌ Erreur extraction: {e}")
    
    def verify_datasets(self):
        """Vérifie que tous les datasets sont présents et valides"""
        print("\n🔍 Vérification des datasets...")
        
        all_valid = True
        for dataset_name, dataset_info in self.datasets.items():
            dataset_path = self.base_dir / dataset_name
            csv_files = list(dataset_path.glob("*.csv"))
            
            if csv_files:
                # Prend le premier fichier CSV trouvé
                csv_file = csv_files[0]
                try:
                    # Test de lecture rapide
                    df = pd.read_csv(csv_file, nrows=5)
                    print(f"   ✅ {dataset_name}: {len(df.columns)} colonnes, {csv_file.name}")
                except Exception as e:
                    print(f"   ❌ {dataset_name}: Fichier corrompu - {e}")
                    all_valid = False
            else:
                print(f"   ❌ {dataset_name}: Aucun fichier CSV trouvé")
                all_valid = False
        
        return all_valid
    
    def create_metadata(self):
        """Crée un fichier metadata pour documenter les datasets"""
        metadata = {
            "project": "Système de Détection de Fraude Avancé",
            "author": "Elvis",
            "datasets": self.datasets
        }
        
        import json
        with open(self.base_dir / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)
        
        print("📄 Metadata créée: data/metadata.json")
    
    def download_all(self):
        """Télécharge tous les datasets"""
        print("🚀 DÉMARRAGE DU TÉLÉCHARGEMENT AUTOMATIQUE")
        print("=" * 50)
        
        # Étape 1: Setup
        self.setup_directories()
        
        # Étape 2: Vérification Kaggle
        if not self.check_kaggle_installation():
            return False
        
        if not self.check_kaggle_config():
            return False
        
        # Étape 3: Téléchargement
        print("\n📥 TÉLÉCHARGEMENT DES DATASETS")
        print("-" * 30)
        
        success_count = 0
        for dataset_name, dataset_info in self.datasets.items():
            if self.download_dataset(dataset_name, dataset_info):
                success_count += 1
        
        # Étape 4: Vérification
        print("\n🔍 VÉRIFICATION FINALE")
        print("-" * 30)
        
        if self.verify_datasets():
            print(f"🎯 SUCCÈS: {success_count}/{len(self.datasets)} datasets téléchargés et validés!")
            
            # Création metadata
            self.create_metadata()
            
            # Affichage structure finale
            print("\n📂 STRUCTURE FINALE:")
            self.show_final_structure()
            
            return True
        else:
            print("❌ ÉCHEC: Certains datasets sont manquants ou corrompus")
            return False
    
    def show_final_structure(self):
        """Affiche la structure finale des dossiers"""
        print("data/")
        for dataset_name in self.datasets.keys():
            dataset_path = self.base_dir / dataset_name
            csv_files = list(dataset_path.glob("*.csv"))
            if csv_files:
                file_size = csv_files[0].stat().st_size / (1024 * 1024)  # MB
                print(f"  ├── {dataset_name}/")
                print(f"  │   └── {csv_files[0].name} ({file_size:.1f} MB)")
            else:
                print(f"  ├── {dataset_name}/ (VIDE)")

def main():
    """Fonction principale"""
    downloader = PowerDatasetDownloader()
    
    try:
        success = downloader.download_all()
        
        if success:
            print("\n🎉 TÉLÉCHARGEMENT TERMINÉ AVEC SUCCÈS!")
            print("\n🚀 PROCHAINES ÉTAPES:")
            print("1. Lancer la Power Fusion: python power_fusion.py")
            print("2. Tester l'intégration: python test_integration.py")
            print("3. Démarrer l'entraînement avancé")
        else:
            print("\n💥 ÉCHEC DU TÉLÉCHARGEMENT")
            print("Vérifie ta configuration Kaggle et réessaie.")
            
    except KeyboardInterrupt:
        print("\n⏹️ Téléchargement interrompu par l'utilisateur")
    except Exception as e:
        print(f"\n💥 ERREUR CRITIQUE: {e}")

if __name__ == "__main__":
    main()