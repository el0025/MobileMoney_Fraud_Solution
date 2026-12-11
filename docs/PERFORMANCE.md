# Performance du chemin critique `/predict`

## Optimisations appliquées

- Le client Redis réutilise un `ConnectionPool` global par URL Redis.
- La résolution `x-api-key -> tenant_id` est faite en mémoire via un dictionnaire
  chargé au démarrage, sans lecture disque ni requête SQL par transaction.
- Le modèle `FraudEvaluationV2` possède des index sur `tenant_id`, `created_at`
  et un index composite `(tenant_id, decision, analyst_verdict)` pour la file de
  revue manuelle.

## Benchmark en mode local

```powershell
.\backend\venv\Scripts\python.exe backend\scripts\benchmark_predict.py `
  --mode in-process `
  --requests 60 `
  --concurrency 4 `
  --p95-target-ms 5000
```

Ce mode utilise Flask test client, `fakeredis` et une base SQLite temporaire.
Il sert à détecter les régressions de latence et les erreurs de concurrence.

## Benchmark sur la stack Docker

Après avoir démarré la stack :

```powershell
docker compose up -d
```

Exécuter le benchmark HTTP réel :

```powershell
python backend/scripts/benchmark_predict.py `
  --mode http `
  --url http://localhost/predict `
  --api-key <CLE_API> `
  --requests 500 `
  --concurrency 10 `
  --p95-target-ms 80
```

Le script retourne `0` si le p95 est inférieur ou égal à la cible, sinon `1`.
