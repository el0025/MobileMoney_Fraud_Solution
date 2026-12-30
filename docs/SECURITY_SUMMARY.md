# Synthèse sécurité — Plateforme de détection de fraude Mobile Money

## 1. Architecture

- Backend Flask et services métier Python.
- Frontend React servi par Nginx.
- PostgreSQL pour les données applicatives et l'audit.
- Redis pour la vélocité, l'idempotence et le rate limiting.
- Gunicorn derrière Nginx, TLS 1.2/1.3.
- Déploiement pilote par conteneurs avec backend non-root.

## 2. Authentification des utilisateurs

- Mots de passe hachés avec bcrypt.
- Politique minimale de 12 caractères avec majuscule, minuscule, chiffre et
  caractère spécial.
- Changement obligatoire du mot de passe temporaire à la première connexion.
- Access token courte durée conservé uniquement en mémoire côté React.
- Refresh token en cookie HttpOnly, Secure et SameSite=Lax.
- Claim strict `access` / `refresh` ; un refresh token est refusé sur les
  routes API et un access token est refusé sur `/refresh`.
- MFA TOTP avec confirmation lors de l'activation et anti-rejeu du jeton de
  défi.
- SSO OIDC avec validation de l'émetteur, de l'audience, de la signature, de
  l'état et du nonce.

## 3. Accès partenaires

- Clé API dédiée par tenant.
- Scope explicite `predict`.
- Expiration configurable et révocation immédiate.
- Statistiques d'utilisation sans stockage de la clé en clair.
- Aucune clé API dans le frontend ou dans `localStorage`.
- Idempotence par `transaction_id` et rejet `409` en cas de conflit.
- Rate limiting par empreinte de clé API validée.

## 4. Isolation multi-tenant

- Chaque transaction, statistique, clé API et ressource d'audit est filtrée par
  tenant.
- Les rôles `admin` et `user` sont contrôlés côté serveur.
- Les routes d'administration, de revue et d'export exigent un JWT admin.
- Les suppressions d'historique transactionnel sont désactivées.

## 5. Protection des données et secrets

- HTTPS obligatoire en production et cookies `Secure`.
- Secrets fournis par fichiers, jamais versionnés.
- Docker Compose projette uniquement les secrets nécessaires aux services.
- PostgreSQL et Redis ne sont pas exposés publiquement en production.
- Journalisation JSON sans corps de requête, mot de passe, e-mail ou clé API.
- Identifiant de requête `X-Request-ID` pour la corrélation.
- Sauvegardes PostgreSQL avec empreinte SHA-256 et restauration de contrôle.
- Rétention configurable : évaluations, audit et jetons révoqués.

## 6. Qualité et audit

- Décisions explicables par détecteur et liste de raisons.
- Journal d'audit filtrable, paginé et exportable.
- Qualification analyste `CONFIRMED_FRAUD` / `FALSE_POSITIVE`.
- Import contrôlé des labels partenaires avec journalisation.
- Calcul du Recall, de la précision et du taux de faux positifs avec
  avertissement sur les échantillons insuffisants.

## 7. Limites à connaître

- Le moteur actuel repose sur des règles expertes configurables ; il ne
  constitue pas encore un modèle statistique entraîné.
- Les seuils doivent être calibrés avec les données et les fraudes confirmées
  du partenaire.
- La configuration fournie est adaptée à un pilote sur serveur unique. Une
  offre SaaS multi-clients nécessitera une architecture redondante et des
  services managés ou hautement disponibles.
- Aucune certification externe (ISO, SOC ou équivalent) n'est revendiquée par
  ce document.

## 8. Responsabilités du partenaire

- Protéger sa clé API dans un coffre-fort ;
- ne pas envoyer de données hors du périmètre convenu ;
- maintenir son fournisseur d'identité et ses propres accès ;
- signaler les incidents et fournir les labels validés par son équipe fraude.
