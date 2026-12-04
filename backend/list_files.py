# list_files.py
import os
from pathlib import Path

print("📁 CONTENU DU DOSSIER ACTUEL:")
print("="*60)

current_dir = Path(".")
for item in current_dir.iterdir():
    if item.is_file():
        print(f"📄 {item.name}")
    elif item.is_dir():
        print(f"📂 {item.name}/")

print("\n📁 CONTENU DU DOSSIER PARENT:")
print("="*60)
parent_dir = Path("..")
for item in parent_dir.iterdir():
    if item.is_file():
        print(f"📄 {item.name}")
    elif item.is_dir():
        print(f"📂 {item.name}/")

# Chercher spécifiquement les fichiers .pkl, .pk1, .pickle
print("\n🔍 RECHERCHE DES FICHIERS DE MODÈLES:")
print("="*60)

model_extensions = ['.pkl', '.pk1', '.pickle', '.joblib', '.model']
model_files = []

for root, dirs, files in os.walk('.'):
    for file in files:
        if any(file.endswith(ext) for ext in model_extensions):
            full_path = os.path.join(root, file)
            model_files.append(full_path)
            print(f"✅ {full_path}")

if not model_files:
    print("❌ Aucun fichier de modèle trouvé")
else:
    print(f"\n🎯 Total fichiers modèles trouvés: {len(model_files)}")