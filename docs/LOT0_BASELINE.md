# Lot 0 — Rapport de gel et de caractérisation

Date : 2026-12-15

## Point de sauvegarde Git

- Branche : `refactor/lot0-baseline`
- Commit de gel : `1454e9c`
- Tag : `pre-lot0-refactorisation`
- Dépôt distant : `https://github.com/el0025/MobileMoney_Fraud_Solution.git`
- Branche et tag poussés sur `origin`.

## Sauvegardes locales hors Git

Les copies locales suivantes sont conservées dans `backups/lot0-2026-12-15/`,
dossier ignoré par Git :

- `backend/users.db` ;
- `backend/instance/transactions.db` ;
- `backend/.env` ;
- `frontend/.env`.

Ces sauvegardes ne doivent jamais être ajoutées au dépôt.

## Inventaire des données locales

### `backend/users.db`

- 2 comptes utilisateurs : 1 administrateur et 1 utilisateur standard ;
- 13 entrées dans `token_blacklist`.

### `backend/instance/transactions.db`

- table legacy `transactions` : 20 lignes ;
- table `fraud_evaluations_v2` : 0 ligne ;
- index présents pour la file de revue et l’isolation par tenant.

## Inventaire du runtime legacy

`backend/app.py` charge encore au démarrage :

- `FraudDetectionService` ;
- `AdaptiveVotingSystem` ;
- `PreCrimeDetector` ;
- `RealTimeDashboard` et `AlertSystem` ;
- huit fichiers de modèles dans `backend/models/`, soit 58 431 534 octets.

Routes legacy encore présentes :

- `/v1/predict` ;
- `/transactions` ;
- `/metrics` ;
- `/download-report` ;
- `/admin/transactions` ;
- `/logs` ;
- `/config/threshold` ;
- `/admin/set-threshold` ;
- `/admin/logs` ;
- `/admin/logs/view` ;
- `/retrain` ;
- `/receive_alert` ;
- `/model_explanations`.

Le contrat v2 reste porté par les routes `/v2/predict` et `/predict`.

## Caractérisation des comportements

La suite existante a été complétée par `tests/test_lot0_characterization.py` :

- révocation d’un access token au logout et suppression du cookie de refresh ;
- protection admin de `/v2/transactions/review-queue` ;
- refus de `/v2/predict` sans clé API.

Résultats de référence :

- `pytest -q` : **45 passed**, 3 avertissements non bloquants ;
- `npm run build` : compilation réussie, aucune erreur.

Les avertissements observés concernent :

- la sérialisation historique du modèle XGBoost ;
- l’évolution des sorties LightGBM dans SHAP ;
- la détection du nombre de cœurs CPU dans l’environnement local.

## Anomalies et risques à traiter dans les lots suivants

1. **Collision possible des JWT de login**
   Les JWT émis par `/login` ne contiennent pas de `jti`. Deux connexions
   identiques dans la même seconde peuvent produire le même token ; un logout
   peut alors révoquer l’autre session. À corriger dans le lot identité.

2. **Email utilisateur journalisé au logout**
   Le handler `/logout` journalise l’email utilisateur. Cette donnée doit être
   retirée ou pseudonymisée dans le lot sécurité/observabilité.

3. **Textes backend corrompus**
   Plusieurs messages d’erreur et commentaires contiennent du mojibake. Le
   runtime doit être nettoyé avant le pilote.

4. **Cœur legacy toujours chargé**
   Les modèles `.pkl` et les services anciens sont chargés alors que le moteur
   v2 n’en dépend pas. Traitement prévu au lot suppression du legacy.

5. **Authentification encore sur SQLite**
   `users.db` et `token_blacklist` ne sont pas persistés ni scalables en
   déploiement multi-conteneurs. Traitement prévu au lot PostgreSQL/Alembic.

6. **Clé API partenaire dans le navigateur**
   Le cockpit utilise `REACT_APP_API_KEY` en développement. Le build Docker ne
   transmet pas cette clé. Le cockpit devra utiliser un endpoint JWT interne.

7. **Migrations absentes**
   Le schéma est créé par `db.create_all()`. Alembic est requis avant le pilote.

Ces anomalies sont documentées mais n’ont pas été corrigées dans le Lot 0,
conformément à l’objectif de gel du comportement existant.
