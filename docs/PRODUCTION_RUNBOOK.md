# Runbook d'exploitation production

Ce document décrit l'exploitation de la plateforme de détection de fraude en
mode pilote ou production. Il couvre le déploiement, les secrets, le
provisionnement des clients, les sauvegardes, la restauration, la rétention et
la supervision minimale.

## 1. Architecture de production

Le fichier `docker-compose.prod.yml` déclare quatre services :

- `db` : PostgreSQL 16 avec mot de passe lu depuis un fichier secret ;
- `redis` : Redis protégé par mot de passe, persistance AOF activée ;
- `backend` : image non-root, migrations Alembic puis Gunicorn ;
- `nginx` : terminaison TLS, redirection HTTP vers HTTPS et proxy applicatif.

PostgreSQL et Redis ne sont pas publiés sur l'hôte. Seuls les ports `80` et
`443` sont exposés.

## 2. Prérequis externes

Avant le démarrage, l'exploitant doit fournir :

- un nom de domaine pointant vers le serveur ;
- un certificat TLS reconnu et sa clé privée ;
- un répertoire de secrets inaccessible aux utilisateurs non autorisés ;
- un stockage de sauvegarde chiffré et hors du serveur applicatif ;
- la cible de collecte des journaux et des alertes.

Le certificat auto-signé de développement ne doit jamais être utilisé en
production.

## 3. Fichiers de secrets

Créer un répertoire `secrets/` exclu par Git. Sur Linux, limiter les
permissions à l'utilisateur d'exploitation (`0700` pour le répertoire et
`0600` pour les fichiers). Docker Compose monte chaque fichier individuellement
dans `/run/secrets` avec une permission de lecture compatible avec le
conteneur concerné. Les fichiers peuvent être écrits par un agent de
coffre-fort ou par la plateforme d'orchestration.

Fichiers requis :

| Fichier | Contenu |
| --- | --- |
| `postgres_password` | Mot de passe fort du rôle PostgreSQL applicatif |
| `redis_password` | Mot de passe Redis |
| `database_url` | `postgresql+psycopg2://fraud:<mot-de-passe>@db:5432/fraud_detection` |
| `redis_url` | `redis://:<mot-de-passe>@redis:6379/0` |
| `jwt_secret` | Valeur aléatoire d'au moins 32 octets |
| `api_key` | Clé de service initiale, jamais exposée au frontend |
| `tenant_api_keys` | Objet JSON de clés de bootstrap, par exemple `{}` |
| `oidc_client_secret` | Optionnel, uniquement si le SSO OIDC est activé |

Ne jamais transmettre ces valeurs en argument de ligne de commande, dans un
chat ou dans un ticket.

## 4. Configuration et démarrage

1. Copier le modèle non secret :

```powershell
Copy-Item .env.production.example .env.production
```

2. Renseigner le domaine public, les chemins des secrets et les chemins des
   certificats dans `.env.production`.
   La variable `RATE_LIMIT_DEFAULT` fixe la limite par défaut par clé API
   (valeur pilote : `1000 per minute`). Elle doit être ajustée selon le
   contrat du partenaire et la capacité de l'infrastructure.
3. Placer les certificats dans les chemins définis par `TLS_CERT_PATH` et
   `TLS_KEY_PATH`.
4. Construire et démarrer :

```powershell
docker compose -f docker-compose.prod.yml `
  --env-file .env.production up -d --build
```

Si le SSO OIDC est activé, ajouter le fichier Compose complémentaire :

```powershell
docker compose `
  -f docker-compose.prod.yml `
  -f docker-compose.oidc.yml `
  --env-file .env.production up -d --build
```

5. Contrôler l'état :

```powershell
docker compose -f docker-compose.prod.yml `
  --env-file .env.production ps

docker compose -f docker-compose.prod.yml `
  --env-file .env.production logs --tail=200 backend
```

6. Vérifier les endpoints publics :

- `https://<domaine>/system/health` doit renvoyer `200` et `status=OK` ;
- `https://<domaine>/docs/` doit afficher Swagger UI ;
- une requête HTTP sur le port 80 doit rediriger en `301` vers HTTPS.

Le healthcheck échoue en `503` si PostgreSQL ou Redis est indisponible.

## 5. Provisionnement d'un client

Le provisionnement est volontairement réservé à l'opérateur. Il crée le
tenant, son premier administrateur et deux événements d'audit dans la même
transaction.

```powershell
docker compose -f docker-compose.prod.yml `
  --env-file .env.production exec backend `
  python scripts/provision_tenant.py `
  --slug partenaire-a `
  --name "Partenaire A" `
  --admin-email admin@partenaire-a.example
```

Le mot de passe est saisi de façon masquée. Le compte est créé avec
`must_change_password=true`. L'administrateur doit se connecter, changer son
mot de passe, activer la MFA, puis créer les clés API du partenaire depuis
l'interface d'administration.

Pour une automatisation contrôlée uniquement, le mot de passe peut être fourni
par la variable d'environnement `TENANT_ADMIN_PASSWORD` au processus appelé.
Ne jamais l'inscrire dans un script versionné.

## 6. Sauvegardes PostgreSQL

Le script crée une archive au format personnalisé `pg_dump`, calcule une
empreinte SHA-256 et applique une rétention locale.

Exécution avec le Compose de production :

```powershell
python scripts/backup_postgres.py `
  --mode docker `
  --compose-file docker-compose.prod.yml `
  --compose-env-file .env.production `
  --output-dir backups/postgres `
  --retention-days 30
```

La sortie indique le chemin du fichier, sa taille, son SHA-256 et les
sauvegardes locales expirées supprimées. Le fichier et son `.sha256` doivent
ensuite être copiés vers un stockage chiffré hors du serveur.

L'exploitant doit planifier cette commande quotidiennement et vérifier
régulièrement qu'une sauvegarde récente existe. Une sauvegarde non restaurée
n'est pas considérée comme valide.

## 7. Vérification et restauration

Vérifier l'empreinte et la structure de l'archive :

```powershell
python scripts/restore_postgres.py `
  --mode docker `
  --compose-file docker-compose.prod.yml `
  --compose-env-file .env.production `
  --backup backups/postgres/fraud_detection_<horodatage>.dump `
  --verify-only
```

Restaurer dans une base de contrôle séparée :

```powershell
python scripts/restore_postgres.py `
  --mode docker `
  --compose-file docker-compose.prod.yml `
  --compose-env-file .env.production `
  --backup backups/postgres/fraud_detection_<horodatage>.dump `
  --target-db fraud_detection_restore_check
```

Le script refuse par défaut de restaurer directement sur la base source. Pour
un exercice de reprise après sinistre validé par l'exploitant, l'option
`--allow-overwrite` peut être utilisée explicitement.

Après la restauration de contrôle, vérifier la présence des tables et de la
version Alembic, par exemple :

```powershell
docker compose -f docker-compose.prod.yml `
  --env-file .env.production exec db `
  psql -U fraud -d fraud_detection_restore_check `
  -c "SELECT * FROM alembic_version;"
```

Supprimer ensuite la base de contrôle selon la procédure interne de
l'exploitant.

## 8. Politique de rétention

Les durées par défaut validées sont :

- évaluations de fraude : `730` jours ;
- journal d'audit : `1 825` jours ;
- jetons JWT révoqués expirés : `30` jours.

Simulation sans suppression :

```powershell
docker compose -f docker-compose.prod.yml `
  --env-file .env.production exec backend `
  python scripts/purge_expired_data.py
```

Application après revue du rapport :

```powershell
docker compose -f docker-compose.prod.yml `
  --env-file .env.production exec backend `
  python scripts/purge_expired_data.py --apply
```

La purge s'exécute par défaut en simulation. Elle ajoute un événement d'audit
`data.retention_purged` lorsqu'elle supprime des données.

## 9. Journalisation et supervision

Le backend émet des journaux JSON sur la sortie standard. Chaque requête
contient :

- `request_id` ;
- `method`, `path`, `status` et `duration_ms` ;
- `tenant_id` lorsqu'il est connu ;
- aucun corps de requête, mot de passe, clé API ou adresse e-mail.

Le client peut envoyer un `X-Request-ID` valide ; il est conservé et renvoyé
dans la réponse. Sinon, le backend génère un identifiant.

La supervision minimale doit surveiller :

- `/system/health` et son code HTTP ;
- redémarrages répétés des conteneurs ;
- réponses `429` anormales liées à `RATE_LIMIT_DEFAULT` ;
- erreurs HTTP `5xx` et latence p95 ;
- espace disque PostgreSQL et volume des sauvegardes ;
- durée de validité du certificat TLS et des clés API.

Les alertes et la collecte centralisée doivent être branchées sur la
plateforme d'exploitation retenue.

## 10. Certificats et rotation

- Remplacer les certificats avant expiration et recharger Nginx :
  `docker compose -f docker-compose.prod.yml --env-file .env.production exec nginx nginx -s reload`.
- Renouveler une clé API en créant une nouvelle clé, en basculant le
  partenaire, puis en révoquant l'ancienne.
- Après rotation de `JWT_SECRET`, prévenir les utilisateurs : toutes les
  sessions existantes seront invalidées.
- Toute rotation de secret doit être tracée dans la procédure interne.

## 11. Checklist avant ouverture à un partenaire

- [ ] Domaine réel résolu et certificat TLS reconnu monté en lecture seule.
- [ ] `COOKIE_SECURE=true` et redirection HTTP vers HTTPS vérifiés.
- [ ] Secrets absents de Git et permissions des fichiers contrôlées.
- [ ] Mot de passe PostgreSQL et Redis robustes, ports non publiés.
- [ ] Backend exécuté en utilisateur non-root.
- [ ] Migrations Alembic au niveau `head`.
- [ ] `/system/health` en `200`, `/docs/` accessible en HTTPS.
- [ ] Premier tenant provisionné par le script opérateur.
- [ ] Administrateur ayant changé son mot de passe et activé la MFA.
- [ ] Clé API à scope `predict` et expiration créée et testée.
- [ ] Limite `RATE_LIMIT_DEFAULT` revue et adaptée au contrat partenaire.
- [ ] SSO OIDC validé avec le fournisseur réel si l'option est active.
- [ ] Sauvegarde créée, empreinte vérifiée et restauration de contrôle testée.
- [ ] Politique de rétention revue et planificateur configuré.
- [ ] Journaux JSON collectés et alertes `/system/health` / `5xx` configurées.
- [ ] Procédure d'accès à la base, aux logs et aux sauvegardes documentée.
