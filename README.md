# Détection de fraude Mobile Money — API v2

Plateforme B2B de détection de fraude pour les paiements Mobile Money
(PAYIN, P2P, PAYOUT, CASHOUT). Le backend Flask expose une API v2 de scoring
et de décision ; le frontend React fournit un cockpit d'analyse et une file de
revue analyste.

## Architecture

- `backend/` : API Flask, validation Pydantic, détecteurs de fraude, compteurs
  Redis, persistance PostgreSQL, authentification JWT et clés API partenaires.
- `frontend/` : cockpit React/MUI (analyse et espace admin).
- `nginx/` : sert le frontend buildé et proxifie l'API.
- `docs/` : spécification OpenAPI, collection Postman, guide Shadow Mode,
  documentation performance.
- `tests/` : tests de non-régression.
- `docker-compose.yml` : PostgreSQL 16, Redis, backend Gunicorn et Nginx.

## Démarrage avec Docker

Prérequis : Docker Desktop.

1. Créer le fichier d'environnement à partir de l'exemple et renseigner les
   secrets :
   `Copy-Item .env.example .env`
2. Construire et démarrer la stack :
   `docker compose up -d --build`
3. Vérifier l'état :
   `docker compose ps`
   puis `https://localhost/system/health`
4. Ouvrir l'application : `https://localhost`
   Pour supprimer l'avertissement Chrome en développement, installer une seule
   fois l'autorité locale dans le magasin utilisateur Windows :
   `.\scripts\install-local-ca.ps1`, puis redémarrer complètement Chrome.
5. Créer ou réinitialiser les comptes locaux si nécessaire :
   `docker compose exec -it backend python scripts/seed_local_users.py --temporary`
   Les mots de passe sont saisis de façon masquée. `--temporary` impose leur
   changement à la première connexion. En environnement non interactif,
   utiliser `SEED_ADMIN_PASSWORD` et `SEED_USER_PASSWORD`.

## Déploiement de production

Le déploiement de production utilise un fichier Compose séparé, des secrets
montés en lecture seule, un compte non-root pour le backend et des
certificats TLS fournis par l'exploitant :

```powershell
Copy-Item .env.production.example .env.production
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

Ne jamais démarrer la production avec `docker-compose.yml` seul ou avec les
valeurs d'exemple.

La procédure complète est disponible dans
[docs/PRODUCTION_RUNBOOK.md](docs/PRODUCTION_RUNBOOK.md).

## Endpoints principaux

- `POST /predict` et `POST /v2/predict` : évaluation B2B (`X-API-Key`).
- `POST /v2/cockpit/predict` : évaluation depuis le cockpit (JWT utilisateur).
- `POST /v2/auth/change-password` : changement de mot de passe (JWT utilisateur).
- `GET /v2/auth/mfa/status`, `POST /v2/auth/mfa/setup`, `enable`, `disable` :
  authentification à deux facteurs TOTP (JWT utilisateur).
- `GET /auth/oidc/status`, `GET /auth/oidc/login` et
  `GET /auth/oidc/callback` : connexion SSO OIDC lorsque le fournisseur est
  configuré.
- `GET/POST /v2/users` : liste et création des utilisateurs du tenant (admin).
- `PATCH /v2/users/<id>` : changement de rôle ou activation/désactivation
  (admin).
- `POST /v2/users/<id>/reset-password` : réinitialisation du mot de passe avec
  mot de passe temporaire et changement obligatoire (admin).
- `GET/POST /v2/api-keys` : liste et création des clés API du tenant (admin).
- Les clés API portent des scopes (`predict`), une expiration optionnelle et
  des compteurs d'usage (`usage_count`, `last_used_at`).
- `POST /v2/api-keys/<id>/revoke` : révocation d'une clé API (admin).
- `GET /v2/audit-logs` : journal d'audit filtrable et paginé (admin).
- `GET /v2/audit-logs/export` : export CSV filtré du journal d'audit (admin).
- `PATCH /v2/transactions/<transaction_id>/review` : qualification analyste
  (admin).
- `GET /v2/transactions/review-queue` : file de revue manuelle (admin).
- `GET /v2/pilot/quality` : Recall, précision, faux positifs et matrice de
  confusion du pilote (admin).
- `GET /system/health` : supervision API, PostgreSQL et Redis.
- `GET /openapi.json` : spécification OpenAPI 3.0.3.
- `GET /docs/` : documentation interactive Swagger UI.

## Exploitation

- `backend/scripts/provision_tenant.py` : création sécurisée d'un tenant et de
  son premier administrateur.
- `backend/scripts/purge_expired_data.py` : simulation ou application de la
  politique de rétention.
- `scripts/backup_postgres.py` : sauvegarde PostgreSQL compressée avec
  empreinte SHA-256.
- `scripts/restore_postgres.py` : vérification et restauration vers une base
  de contrôle.
- `backend/scripts/benchmark_predict.py` : benchmark in-process ou HTTPS.
- `backend/scripts/seed_demo_transactions.py` : données synthétiques d'un
  tenant de démonstration isolé, avec pack RDC `CDF` par défaut et packs
  multi-devises pour le sandbox.
- `backend/scripts/import_pilot_labels.py` : import contrôlé des fraudes
  confirmées et faux positifs fournis par le partenaire.

## Tests

Depuis la racine :

`backend\venv\Scripts\python.exe -m pytest -q`

## Documentation

- [OpenAPI](docs/openapi.json)
- [Documentation interactive](https://localhost/docs) (`/docs`)
- [Collection Postman](docs/postman_collection.json)
- [Onboarding pilote](docs/PILOT_ONBOARDING.md)
- [Guide Shadow Mode](docs/SHADOW_MODE_GUIDE.md)
- [Performance](docs/PERFORMANCE.md)
- [Secrets et HTTPS](docs/SECRETS.md)
- [Runbook production](docs/PRODUCTION_RUNBOOK.md)
- [Offre de pilote](docs/PILOT_OFFER.md)
- [Scénario de démonstration](docs/DEMO_SCRIPT.md)
- [Synthèse sécurité](docs/SECURITY_SUMMARY.md)
- [Modèle de rapport de pilote](docs/PILOT_REPORT_TEMPLATE.md)
- [Guide de recette manuelle](docs/MANUAL_TEST_GUIDE.md)

## Sécurité

- Mots de passe hachés avec bcrypt.
- Changement de mot de passe obligatoire à la première connexion
  (`must_change_password`).
- JWT d'accès courts et refresh en cookie HttpOnly.
- MFA TOTP configurable par utilisateur et SSO OIDC pour les organisations.
- Clés API partenaires isolées par tenant, avec scopes, expiration et
  statistiques d'usage, absentes du frontend.
- Audit filtrable, paginé et exportable en CSV.
- HTTPS/TLS via Nginx, cookies `Secure` et secrets lus depuis `.env` ou des
  fichiers montés (`*_FILE`) pour un coffre-fort.
