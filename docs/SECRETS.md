# Secrets, HTTPS et durcissement production

## Principe

- Ne jamais versionner `.env`, les clés API, les mots de passe ni les clés
  privées TLS.
- En production, les secrets doivent provenir d'un coffre-fort d'entreprise
  (gestionnaire de secrets cloud, Vault interne) ou des secrets natifs de
  l'orchestrateur (Docker secrets, Kubernetes Secrets, agent de coffre-fort).
- L'application lit en priorité une variable `<NOM>_FILE` pointant vers un
  fichier monté, puis la variable d'environnement classique.

## Variables supportées

| Variable | Fichier prioritaire | Usage |
| --- | --- | --- |
| `JWT_SECRET` | `JWT_SECRET_FILE` | Signature des JWT |
| `API_KEY` | `API_KEY_FILE` | Clé de service par défaut |
| `DATABASE_URL` | `DATABASE_URL_FILE` | Connexion PostgreSQL |
| `REDIS_URL` | `REDIS_URL_FILE` | Connexion Redis |
| `TENANT_API_KEYS` | `TENANT_API_KEYS_FILE` | Clés partenaires de bootstrap |
| `OIDC_CLIENT_SECRET` | `OIDC_CLIENT_SECRET_FILE` | Secret client OIDC |
| `POSTGRES_PASSWORD` | — | Initialisation PostgreSQL (Compose) |

Exemple de variables en production :

```dotenv
JWT_SECRET_FILE=/run/secrets/jwt_secret
API_KEY_FILE=/run/secrets/api_key
DATABASE_URL_FILE=/run/secrets/database_url
REDIS_URL_FILE=/run/secrets/redis_url
TENANT_API_KEYS_FILE=/run/secrets/tenant_api_keys
OIDC_CLIENT_SECRET_FILE=/run/secrets/oidc_client_secret
COOKIE_SECURE=true
FRONTEND_URL=https://api.exemple-client.com
```

## Rotation

- **Clés API partenaires** : créer une nouvelle clé dans l'admin, la transmettre
  par un canal sécurisé, faire basculer le partenaire, puis révoquer l'ancienne.
- **JWT_SECRET** : planifier une rotation ; le changement invalide les sessions
  existantes (les utilisateurs doivent se reconnecter).
- **Mot de passe PostgreSQL** : mettre à jour le secret, exécuter
  `ALTER USER ... WITH PASSWORD ...`, redémarrer le backend.
- **PostgreSQL** : sauvegardes chiffrées et restauration testée avant le pilote.

## HTTPS

- Nginx écoute sur `443` avec TLS 1.2/1.3 et redirige `80` vers `443`.
- En local, le conteneur génère une autorité de développement dédiée et un
  certificat serveur `localhost` de 90 jours. Le certificat serveur porte
  `CA:FALSE` et les extensions `serverAuth` et `subjectAltName`.
- Installer une seule fois le certificat public de l'autorité locale dans le
  magasin utilisateur Windows, puis redémarrer Chrome :

```powershell
.\scripts\install-local-ca.ps1
```

- La clé privée de l'autorité reste dans le volume Docker local et n'est
  jamais versionnée. Le script `install-local-ca.ps1 -ExportOnly` permet
  uniquement d'exporter le certificat public.
- En production, monter les certificats réels :

```yaml
  nginx:
    volumes:
      - ./nginx/certs/fullchain.pem:/etc/nginx/certs/fullchain.pem:ro
      - ./nginx/certs/privkey.pem:/etc/nginx/certs/privkey.pem:ro
```

- `COOKIE_SECURE=true` est obligatoire derrière HTTPS.
- En production, monter uniquement des certificats émis par une autorité
  reconnue. Le mode `external` refuse de démarrer si `fullchain.pem` ou
  `privkey.pem` est absent : aucun certificat local n'est généré.
- Ne jamais placer `OIDC_CLIENT_SECRET`, une clé API ou un mot de passe dans
  une variable de build frontend.
- HSTS (`Strict-Transport-Security`) peut être ajouté au proxy ou au load
  balancer une fois le domaine et les certificats validés.

## Compatibilité coffre-fort

Avec Vault Agent ou Kubernetes, monter les secrets comme fichiers en lecture
seule (permissions `0400` ou `0440`) et exposer uniquement les variables
`*_FILE`. Ne jamais passer de secret en argument de ligne de commande.

## Déploiement Docker de production

Le fichier `docker-compose.prod.yml` sépare les secrets de la configuration
non sensible :

- `.env.production` contient uniquement les paramètres non secrets et les
  chemins vers les fichiers ;
- `secrets/` contient les fichiers montés en lecture seule dans les
  conteneurs ;
- `nginx/certs/` reçoit le certificat public et la clé privée TLS fournis par
  l'exploitant.

Ces trois emplacements sont ignorés par Git.

Fichiers de secrets attendus dans `APP_SECRETS_DIR` :

- `postgres_password` ;
- `redis_password` ;
- `database_url` ;
- `redis_url` ;
- `jwt_secret` ;
- `api_key` ;
- `tenant_api_keys` ;
- `oidc_client_secret` si le SSO est activé.

Le backend lit ces valeurs via `DATABASE_URL_FILE`, `REDIS_URL_FILE`,
`JWT_SECRET_FILE`, `API_KEY_FILE`, `TENANT_API_KEYS_FILE` et
`OIDC_CLIENT_SECRET_FILE`. Redis est lancé avec un mot de passe obligatoire et
PostgreSQL lit `POSTGRES_PASSWORD_FILE`.

Les fichiers restent en `0600` sur l'hôte. Docker Compose les projette
individuellement dans `/run/secrets` avec les permissions de lecture adaptées
au conteneur, sans monter tout le répertoire hôte. Le backend non-root peut
donc lire uniquement les secrets qui lui sont attribués.

Si le SSO OIDC est activé, ajouter le fichier Compose complémentaire :

```powershell
docker compose `
  -f docker-compose.prod.yml `
  -f docker-compose.oidc.yml `
  --env-file .env.production up -d --build
```

Le conteneur backend s'exécute avec un utilisateur système non privilégié. Les
ports PostgreSQL et Redis ne sont pas publiés hors du réseau Docker.

La procédure de déploiement, de sauvegarde, de restauration et de rotation est
détaillée dans [PRODUCTION_RUNBOOK.md](PRODUCTION_RUNBOOK.md).
