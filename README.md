# Application de détection de fraudes avec Machine Learning

Ce projet a été développé dans le cadre de mon mémoire de licence.  
Il permet d’identifier et bloquer des transactions financières frauduleuses avant leur validation, 
grâce à plusieurs modèles de Machine Learning (Random Forest, XGBoost, LightGBM).

## Structure du projet
- **backend/** → API Flask (Python), chargement des modèles ML, base de données SQLite.
- **frontend/** → Interface utilisateur en React.
- **models/** → Modèles entraînés (`.pkl`) utilisés pour les prédictions.
- **scripts/** → Scripts d’analyse et génération de données.

## Installation

### Backend (Flask)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py


Frontend (React)

cd frontend
npm install
npm start


Auteur

👤 Elvis Lutete (@el0025)
