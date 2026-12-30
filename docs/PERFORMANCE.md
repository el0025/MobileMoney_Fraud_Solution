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

Fournir la clé API par variable d'environnement, sans l'inscrire dans la ligne
de commande :

```powershell
$env:FRAUD_API_KEY = "<CLE_API>"

.\backend\venv\Scripts\python.exe backend\scripts\benchmark_predict.py `
  --mode http `
  --url https://localhost/predict `
  --requests 500 `
  --concurrency 10 `
  --p95-target-ms 80
```

Le certificat local étant auto-signé, ajouter `--insecure` uniquement pour ce
test local. Cette option ne doit jamais être utilisée sur le domaine réel :

```powershell
.\backend\venv\Scripts\python.exe backend\scripts\benchmark_predict.py `
  --mode http `
  --url https://localhost/predict `
  --insecure `
  --requests 500 `
  --concurrency 10 `
  --p95-target-ms 80
```

Le script calcule le taux de succès HTTP 200, le débit et les latences min,
p50, p95, p99 et max. Il retourne `0` uniquement si le taux de succès est de
100 % et si le p95 est inférieur ou égal à la cible, sinon `1`.

En production, retirer `--insecure` afin que Python vérifie réellement la
chaîne TLS du domaine.

## Résultats locaux de référence

Mesure effectuée sur la stack Docker locale le 30 décembre 2026 :

- 500 requêtes HTTPS ;
- concurrence : 10 ;
- taux de succès : 100 % (500/500) ;
- débit : environ 369 requêtes/seconde ;
- p50 : 17,26 ms ;
- p95 : 66,85 ms ;
- p99 : 85,14 ms ;
- maximum : 99,20 ms ;
- cible p95 : 80 ms, respectée.

Le test local utilisait le certificat auto-signé (`--insecure`). Ces valeurs
servent de référence de non-régression ; elles doivent être rejouées sur
l'infrastructure cible avec la vérification TLS active avant l'ouverture d'un
pilote.
