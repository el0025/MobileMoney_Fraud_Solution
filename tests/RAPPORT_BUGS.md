# Rapport de bugs et observations — Lot 0

Date du gel : 2026-12-15

## Résultat de la suite

Commande exécutée :

```powershell
.\backend\venv\Scripts\python.exe -m pytest -q
```

Résultat : **45 tests réussis**.

Le build frontend a également été exécuté avec succès :

```powershell
cd frontend
npm.cmd run build
```

## Bugs et risques constatés

### 1. Collision possible des JWT sans `jti`

Les access tokens générés par `/login` ne contiennent pas de `jti`. Deux
connexions identiques dans la même seconde peuvent recevoir le même token.
Un logout peut alors invalider l'autre session.

Ce défaut est reproduit par la caractérisation et devra être corrigé lors de
la migration de l'authentification vers PostgreSQL.

### 2. Email utilisateur présent dans les logs de logout

Le handler `/logout` journalise l'adresse email de l'utilisateur. Cette donnée
personnelle doit être retirée ou pseudonymisée avant le pilote.

### 3. Messages et logs backend corrompus

Plusieurs chaînes d'erreur et commentaires de `backend/app.py` contiennent du
mojibake. Les messages destinés aux utilisateurs et les logs d'exploitation
doivent être nettoyés.

### 4. Cœur legacy chargé au démarrage

`backend/app.py` importe encore les services ML legacy et charge huit modèles
`.pkl`, alors que le moteur v2 n'en dépend pas.

### 5. Authentification SQLite

Les utilisateurs et la blacklist JWT restent dans `backend/users.db`. Cette
base n'est pas adaptée à un déploiement PostgreSQL multi-conteneurs.

### 6. Clé API dans le navigateur

Le cockpit utilise `REACT_APP_API_KEY` en développement, alors que le build
Docker ne fournit pas cette clé. Le cockpit doit passer par un endpoint
interne protégé par JWT.

### 7. Absence de migrations Alembic

Le schéma est créé par `db.create_all()`. Une migration versionnée est requise
avant le pilote.
