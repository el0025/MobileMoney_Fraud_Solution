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
   puis `http://localhost/system/health`
4. Ouvrir l'application : `http://localhost`
5. Créer ou réinitialiser les comptes locaux si nécessaire :
   `docker compose exec -it backend python scripts/seed_local_users.py --temporary`
   Les mots de passe sont saisis de façon masquée. `--temporary` impose leur
   changement à la première connexion. En environnement non interactif,
   utiliser `SEED_ADMIN_PASSWORD` et `SEED_USER_PASSWORD`.

## Endpoints principaux

- `POST /predict` et `POST /v2/predict` : évaluation B2B (`X-API-Key`).
- `POST /v2/cockpit/predict` : évaluation depuis le cockpit (JWT utilisateur).
- `POST /v2/auth/change-password` : changement de mot de passe (JWT utilisateur).
- `GET/POST /v2/users` : liste et création des utilisateurs du tenant (admin).
- `PATCH /v2/users/<id>` : changement de rôle ou activation/désactivation
  (admin).
- `POST /v2/users/<id>/reset-password` : réinitialisation du mot de passe avec
  mot de passe temporaire et changement obligatoire (admin).
- `GET/POST /v2/api-keys` : liste et création des clés API du tenant (admin).
- `POST /v2/api-keys/<id>/revoke` : révocation d'une clé API (admin).
- `PATCH /v2/transactions/<transaction_id>/review` : qualification analyste
  (admin).
- `GET /v2/transactions/review-queue` : file de revue manuelle (admin).
- `GET /system/health` : supervision API, PostgreSQL et Redis.
- `GET /openapi.json` : spécification OpenAPI.

## Tests

Depuis la racine :

`backend\venv\Scripts\python.exe -m pytest -q`

## Documentation

- [OpenAPI](docs/openapi.json)
- [Collection Postman](docs/postman_collection.json)
- [Onboarding pilote](docs/PILOT_ONBOARDING.md)
- [Guide Shadow Mode](docs/SHADOW_MODE_GUIDE.md)
- [Performance](docs/PERFORMANCE.md)

## Sécurité

- Mots de passe hachés avec bcrypt.
- Changement de mot de passe obligatoire à la première connexion
  (`must_change_password`).
- JWT d'accès courts et refresh en cookie HttpOnly.
- Clés API partenaires isolées par tenant, absentes du frontend.
- Secrets lus depuis `.env`, fichier ignoré par Git.
