# Onboarding pilote — Détection de fraude Mobile Money (API v2)

Ce document décrit la procédure d'intégration d'un premier partenaire
(fintech, agrégateur ou opérateur Mobile Money) en mode pilote Shadow Mode.

## 1. Objectif du pilote

- Évaluer l'API de détection de fraude sur le trafic réel du partenaire.
- Fonctionner en **Shadow Mode** : l'appel API est asynchrone et ne bloque
  jamais le paiement.
- Mesurer la latence, la qualité de détection et la charge de revue manuelle
  pendant 14 jours avant toute décision de blocage automatique.

## 2. Architecture et prérequis

- Backend Flask v2, PostgreSQL 16, Redis, Gunicorn et Nginx via Docker Compose.
- URL de base du pilote : `https://api.<domaine-partenaire>` (HTTPS obligatoire
  en production).
- Supervision : `GET /system/health` (200 healthy, 503 degraded).
- Contrat public : `GET /openapi.json`, documentation interactive `GET /docs/`
  et `docs/postman_collection.json`.
- Exploitation : [PRODUCTION_RUNBOOK.md](PRODUCTION_RUNBOOK.md).
- Un tenant et une clé API dédiés par partenaire.

## 3. Attribution et gestion des clés API

Deux mécanismes sont disponibles :

1. **Clé créée depuis l'administration** (`POST /v2/api-keys`) : recommandé
   pour les partenaires. La valeur complète est affichée une seule fois.
   La clé porte le scope `predict`, une expiration optionnelle (1 à 3650
   jours), un compteur d'utilisations et une date de dernière utilisation.
2. **Clé de bootstrap** définie dans `TENANT_API_KEYS` pour l'initialisation
   ou les tests de déploiement.

Exemple de clé de bootstrap :

```dotenv
TENANT_API_KEYS={"<cle_partenaire>":"<tenant_id>"}
```

La variable `API_KEY` reste la clé de service par défaut (tenant `default`).
Une clé expirée renvoie `401` ; une clé sans scope `predict` renvoie `403`.

Bonnes pratiques :

- Format recommandé : préfixe `sk_` suivi d'au moins 32 caractères aléatoires.
- Ne jamais embarquer la clé dans un frontend, une application mobile ou un
  dépôt Git.
- Stocker la clé dans un coffre-fort de secrets côté partenaire.
- Rotation : générer une nouvelle clé, l'ajouter à `TENANT_API_KEYS`,
  redémarrer le backend, basculer le partenaire, puis retirer l'ancienne clé.
- Vérifier que `.env` reste ignoré par Git.

### Comptes utilisateurs et mots de passe

- Le premier administrateur d'un partenaire est créé par le script
  opérateur `backend/scripts/provision_tenant.py`. Ce script crée le tenant,
  l'administrateur et les événements d'audit dans la même transaction, puis
  impose le changement de mot de passe à la première connexion.
- `backend/scripts/seed_local_users.py` est réservé aux comptes locaux de
  développement et ne doit pas être utilisé pour un partenaire.
- Les mots de passe sont hachés avec bcrypt dans PostgreSQL.
- Politique minimale : 12 caractères, une majuscule, une minuscule, un chiffre
  et un caractère spécial.
- Le script de provisionnement saisit les mots de passe de façon masquée
  (`getpass`) et n'accepte pas de mot de passe en argument de ligne de commande.
- Option `--temporary` : le compte doit changer son mot de passe à la première
  connexion (`must_change_password`).
- Endpoint de changement : `POST /v2/auth/change-password` avec
  `current_password` et `new_password` (JWT utilisateur requis).
- Création d'un utilisateur par un administrateur : `POST /register`
  (JWT admin). Si aucun mot de passe n'est fourni, le serveur génère un mot de
  passe temporaire retourné une seule fois ; le compte est créé avec
  `must_change_password=true` et l'utilisateur doit définir son propre mot de
  passe à la première connexion.
- Gestion des utilisateurs du tenant (JWT admin) :
  - `GET /v2/users` : liste des utilisateurs du tenant ;
  - `POST /v2/users` : création (email, rôle `admin` ou `user`) ;
  - `PATCH /v2/users/<id>` : changement de rôle, activation/désactivation ;
  - `POST /v2/users/<id>/reset-password` : mot de passe temporaire et
    changement obligatoire à la connexion suivante.
- Gestion des clés API du tenant (JWT admin) :
  - `GET /v2/api-keys` : liste des clés (préfixe, libellé, statut) ;
  - `POST /v2/api-keys` : création avec `scopes`, `expires_in_days` optionnel,
    valeur complète affichée une seule fois ;
  - `POST /v2/api-keys/<id>/revoke` : révocation immédiate d'une clé.
- MFA TOTP : chaque utilisateur peut configurer un code à 6 chiffres depuis
  son espace de sécurité. L'activation et la désactivation sont journalisées.
  L'activation MFA est fortement recommandée pour les comptes administrateurs.
- SSO OIDC : si `OIDC_ISSUER`, `OIDC_CLIENT_ID` et `OIDC_CLIENT_SECRET` sont
  configurés, un bouton « SSO de l'entreprise » apparaît sur la connexion.
  Le provisionnement automatique peut être limité par domaines autorisés et
  des administrateurs peuvent être désignés par `OIDC_ADMIN_EMAILS`.
- Audit : `GET /v2/audit-logs` accepte `action`, `resource_type`, `actor_id`,
  `date_from`, `date_to`, `page` et `per_page`. L'export CSV reprend les
  mêmes filtres via `GET /v2/audit-logs/export`.
- Qualité du pilote : `GET /v2/pilot/quality` calcule Recall, précision,
  taux de faux positifs et matrice de confusion sur les transactions
  qualifiées du tenant. Un avertissement est renvoyé lorsque l'échantillon
  est inférieur à 30 qualifications.
- Import des résultats : `backend/scripts/import_pilot_labels.py` importe un
  CSV `transaction_id,analyst_verdict` en dry-run par défaut. Utiliser
  `--apply` après revue du rapport pour enregistrer les labels et les événements
  d'audit.

Exemple dans Docker :

```powershell
docker compose cp .\labels-pilote.csv backend:/tmp/labels-pilote.csv
docker compose exec backend python scripts/import_pilot_labels.py `
  --tenant partenaire-a `
  --csv /tmp/labels-pilote.csv
docker compose exec backend python scripts/import_pilot_labels.py `
  --tenant partenaire-a `
  --csv /tmp/labels-pilote.csv `
  --apply
```
- Ne jamais transmettre de mot de passe en clair par chat, e-mail ou ticket.
  Utiliser un gestionnaire de mots de passe ou un coffre-fort.

## 4. Contrat API (résumé)

Endpoint principal : `POST /predict` (alias `POST /v2/predict`).

En-têtes obligatoires :

- `X-API-Key: <cle_partenaire>`
- `Content-Type: application/json`

Champs d'entrée principaux :

- `transaction_id`, `operation_type` (`PAYIN`, `P2P`, `PAYOUT`, `CASHOUT`),
  `sender_id`, `device_id`, `amount`, `balance_before`, `sim_age_hours`,
  `account_profile` (`PARTICULIER`, `COMMERCANT`, `AGENT`),
  `is_new_beneficiary`, `currency` (ISO 4217).
- `receiver_id` obligatoire pour `P2P` et `PAYOUT`.
- `agent_id` obligatoire pour `PAYOUT` et `CASHOUT`.
- `occurred_at` (ISO 8601) et `country` (ISO 3166-1) optionnels.

Réponse normalisée :

- `transaction_id`, `score` (0-100), `risk_level`, `decision`
  (`APPROVE`, `REVIEW`, `DECLINE`), `recommended_action`
  (`ALLOW`, `STEP_UP`, `BLOCK`), `reasons`, `detectors`,
  `generated_at`, `schema_version` (`2.0`).

Codes HTTP :

| Code | Signification |
| --- | --- |
| `200` | Évaluation retournée (ou réponse idempotente en cache) |
| `401` | Clé API manquante ou invalide |
| `403` | Scope API insuffisant |
| `409` | Conflit d'idempotence : même `transaction_id`, payload différent |
| `422` | Payload invalide |
| `429` | Limite de débit dépassée |

Idempotence : chaque tentative doit utiliser un `transaction_id` unique. Un
rejeu avec le même payload renvoie la réponse en cache sans double comptage ;
un payload différent avec le même identifiant renvoie `409 Conflict`.

### Devises et seuils

Le contrat accepte un code devise ISO 4217 sur trois lettres majuscules. Les
seuils configurés pour le pilote sont notamment :

| Devise | Montant élevé | Montant très élevé |
| --- | ---: | ---: |
| `CDF` | 1 000 000 | 3 000 000 |
| `XOF`, `XAF` | 150 000 | 500 000 |
| `GHS` | 3 000 | 10 000 |
| `NGN` | 250 000 | 1 000 000 |
| `KES` | 30 000 | 100 000 |
| `USD` | 300 | 1 000 |

Les seuils `CDF` sont des valeurs pilote pour la RDC et peuvent être
surchargés par `FRAUD_CDF_HIGH_AMOUNT` et
`FRAUD_CDF_VERY_HIGH_AMOUNT`. Ils doivent être calibrés avec l'institution
partenaire avant une décision de production.

Le cockpit et l'API conservent les devises africaines prises en charge par le
produit (`CDF`, `XOF`, `XAF`, `GHS`, `NGN`, `KES`) ainsi que `USD`. `EUR` n'est
pas supporté.

## 5. Intégration Shadow Mode

- Appel asynchrone fire-and-forget, avec un timeout client strict de **150 ms**.
- Ne jamais bloquer ni retarder le flux de paiement.
- Utiliser un `transaction_id` unique par tentative.
- Ne pas journaliser la clé API ni de données personnelles dans les logs.
- Exemples cURL, Python et Node.js : voir [SHADOW_MODE_GUIDE.md](SHADOW_MODE_GUIDE.md).

## 6. Checklist de démarrage (J0)

- [ ] Stack déployée et `GET /system/health` renvoie `OK`.
- [ ] Clé API du tenant créée et testée (`401` sans clé, `200` avec clé).
- [ ] Scope `predict` vérifié et date d'expiration planifiée.
- [ ] Comptes admin/user créés avec mots de passe temporaires et changement
  obligatoire à la première connexion.
- [ ] MFA activée sur les comptes administrateurs ; SSO OIDC testé si activé.
- [ ] Documentation interactive `GET /docs/` accessible en HTTPS.
- [ ] Journal d'audit vérifié et export CSV testé.
- [ ] Métriques `GET /v2/pilot/quality` vérifiées après qualification d'un
  échantillon de transactions.
- [ ] Sauvegarde créée, empreinte vérifiée et restauration de contrôle testée.
- [ ] Politique de rétention revue et planificateur configuré.
- [ ] Journaux JSON collectés et alertes `/system/health` / `5xx` configurées.
- [ ] Smoke test Postman exécuté (`docs/postman_collection.json`).
- [ ] URL en HTTPS avec certificat valide.
- [ ] Clé stockée dans un coffre-fort côté partenaire.
- [ ] Shadow Mode activé sur un échantillon (5 à 10 % du trafic).
- [ ] Contact technique partenaire et canal d'escalade définis.

## 7. Grille d'évaluation sur 14 jours

| Indicateur | Cible indicative | Mesure |
| --- | --- | --- |
| Volume de transactions analysées | Trafic de l'échantillon | Compteur partenaire |
| Latence p95 côté partenaire | <= 80 ms | Histogramme client |
| Taux d'erreur HTTP (hors 200) | < 0,5 % | Logs partenaire |
| Recall sur fraudes confirmées | À valider avec le métier | Revue analyste |
| Taux de faux positifs | À minimiser | Revue analyste |
| Charge de revue manuelle | Capacité de l'équipe | File `REVIEW` |
| Répartition APPROVE / REVIEW / DECLINE | À analyser | API / métriques |

## 8. Critères go / no-go

- Latence p95 <= 80 ms et taux d'erreur < 0,5 % sur la période.
- Qualité de détection jugée suffisante sur les fraudes avérées.
- Charge de revue manuelle compatible avec les capacités de l'équipe.
- Aucun incident de sécurité ni fuite de clé API.

## 9. Sécurité et conformité

- Mots de passe utilisateurs hachés avec bcrypt (PostgreSQL).
- JWT d'accès courts et refresh en cookie HttpOnly.
- MFA TOTP par utilisateur et SSO OIDC avec validation state, nonce, audience
  et signature du jeton d'identité.
- Isolation multi-tenant par clé API et par `tenant_id`.
- Rate limiting adossé à Redis.
- Clés API avec scopes, expiration, révocation et statistiques d'usage.
- Journal d'audit filtrable, paginé et exportable en CSV.
- Aucune clé API ni donnée personnelle dans les logs.
- Journaux JSON corrélés par `X-Request-ID`, sans corps de requête.
- Politique de rétention configurable et purge en dry-run par défaut.
- Sauvegardes PostgreSQL vérifiées par empreinte SHA-256 et restauration de
  contrôle documentée.
- Secrets uniquement dans `.env` ou un coffre-fort, jamais dans Git.

## 10. Support

- Contact technique : `<à compléter>`
- Canal d'escalade : `<à compléter>`
- Documentation : `docs/openapi.json`, `docs/postman_collection.json`,
  `docs/SHADOW_MODE_GUIDE.md`, `docs/PRODUCTION_RUNBOOK.md`,
  `docs/PILOT_OFFER.md`, `docs/PILOT_REPORT_TEMPLATE.md`.
