# Rapport de bugs et observations — Lot 0

## Résultat de la suite

Commande exécutée :

```powershell
.\backend\venv\Scripts\python.exe -m pytest -q
```

Résultat : **6 tests réussis**.

Aucun bug fonctionnel bloquant n'a été révélé par les scénarios demandés :

- authentification valide et invalide ;
- refus d'une route administrateur sans token ;
- autorisation d'une route administrateur avec un token admin ;
- réponse valide de `/predict` avec score et décision ;
- refus de `/transactions` pour un utilisateur de rôle `user`.

## Observations à traiter ultérieurement

### 1. Dépendances d'exécution incomplètes

`backend/requirements.txt` ne déclare pas plusieurs dépendances importées par
l'application :

- `bcrypt` ;
- `Flask-Limiter` ;
- `Flask-SocketIO` ;
- `PyJWT` ;
- `python-dotenv`.

Une installation de production réalisée uniquement depuis ce fichier peut donc
échouer au démarrage. `backend/requirements-dev.txt` les déclare temporairement
pour rendre les tests reproductibles, mais elles devront être replacées dans les
dépendances d'exécution.

### 2. Stockage en mémoire des limites de débit

`Flask-Limiter` signale que son stockage par défaut est en mémoire. En production
multi-processus, les limites peuvent être incohérentes ou facilement contournées
entre plusieurs workers. Il faudra configurer un stockage partagé, par exemple
Redis.

### 3. Sérialisation XGBoost historique

Le chargement des modèles produit un avertissement indiquant qu'un modèle
XGBoost a été sérialisé avec une version antérieure. Le test `/predict` réussit,
mais il faudra réexporter ce modèle dans un format XGBoost supporté avant une
montée de version majeure.
