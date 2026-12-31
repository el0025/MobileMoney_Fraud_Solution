# Guide de recette manuelle

## 1. Données utilisées

Le dataset public ULB n'est pas présent dans le dépôt courant. La recette
manuelle utilise donc les scénarios synthétiques Mobile Money du Lot Pilote.
Ils traversent le vrai pipeline de validation, Redis, les détecteurs, la
décision et la persistance PostgreSQL.

Le pack par défaut est le **pilote RDC** : devise `CDF`, pays `CD` et montants
calibrés sur les seuils CDF. Pour tester un autre marché du sandbox, ajouter
`--market xof`, `xaf`, `ghs`, `ngn`, `kes` ou `usd`.

Les scénarios couvrent :

- trafic légitime `PAYIN` et `P2P` ;
- profil `COMMERCANT` ;
- passage éclair ;
- ingénierie sociale ;
- SIM swap ;
- collusion agent.

## 2. Préparation de la stack

Depuis la racine :

```powershell
docker compose up -d --build
docker compose ps
```

La page `https://localhost/system/health` doit renvoyer `200`.

## 3. Créer un tenant de test isolé

```powershell
docker compose exec backend python scripts/provision_tenant.py `
  --slug demo-manuel `
  --name "Démonstration manuelle" `
  --admin-email demo-manuel@local.test
```

Choisir un mot de passe fort à la saisie masquée. Le compte est créé avec
`must_change_password=true` et ne touche pas les comptes locaux existants.

## 4. Générer les transactions synthétiques

```powershell
docker compose exec backend python scripts/seed_demo_transactions.py `
  --tenant demo-manuel `
  --run-id manual `
  --market cd `
  --reset
```

Résultat attendu : 12 transactions et la répartition suivante.

| Transaction | Décision | Score |
| --- | --- | ---: |
| `demo-manual-tx-01` | `APPROVE` | 0 |
| `demo-manual-tx-02` | `REVIEW` | 55 |
| `demo-manual-tx-03` | `APPROVE` | 0 |
| `demo-manual-tx-04` | `APPROVE` | 0 |
| `demo-manual-tx-05` | `DECLINE` | 100 |
| `demo-manual-tx-06` | `REVIEW` | 55 |
| `demo-manual-tx-07` | `DECLINE` | 100 |
| `demo-manual-tx-08` | `DECLINE` | 100 |
| `demo-manual-tx-09` | `APPROVE` | 0 |
| `demo-manual-tx-10` | `APPROVE` | 0 |
| `demo-manual-tx-11` | `APPROVE` | 0 |
| `demo-manual-tx-12` | `DECLINE` | 100 |

## 5. Connexion administrateur

1. Ouvrir `https://localhost`.
2. Se connecter avec `demo-manuel@local.test`.
3. Définir un nouveau mot de passe fort.
4. Vérifier l'arrivée sur l'administration.

Contrôles :

- la file de revue contient initialement deux transactions `REVIEW` ;
- les évaluations affichent 6 `APPROVE`, 2 `REVIEW` et 4 `DECLINE` ;
- le bouton « Qualité du pilote » ouvre la page des métriques.

## 6. Tester les scénarios du cockpit

Créer un utilisateur standard depuis le panneau « Utilisateurs » de
l'administration, récupérer son mot de passe temporaire, se déconnecter puis
se connecter avec ce compte.

Sur le cockpit, tester les quatre boutons de scénarios rapides :

1. « Légitime (P2P) » : score faible et décision `APPROVE`.
2. « Pass-through » : le cockpit exécute automatiquement un `PAYIN` puis un
   `CASHOUT` dans le même scénario ; le détecteur pass-through doit être
   déclenché uniquement après ce dépôt récent.
3. « SIM Swap critique » : décision `DECLINE` ou `REVIEW` avec signaux SIM.
4. « Ingénierie sociale » : nouveau bénéficiaire et vidange du solde.

Vérifier pour chaque appel :

- le score global ;
- le badge de décision et l'action recommandée ;
- la latence affichée ;
- les raisons explicables ;
- les quatre cartes de détecteurs ;
- l'apparition de la transaction dans l'administration du tenant.

## 7. Tester la file de revue et l'audit

En administrateur :

1. Qualifier une transaction en « Confirmer Fraude ».
2. Qualifier une autre en « Faux Positif ».
3. Vérifier que la file diminue.
4. Ouvrir le journal d'audit et filtrer sur `transaction.reviewed`.
5. Vérifier que l'export CSV contient les événements filtrés.

## 8. Tester l'import des labels et la qualité

Pour obtenir un résultat déterministe, réinitialiser d'abord les transactions :

```powershell
docker compose exec backend python scripts/seed_demo_transactions.py `
  --tenant demo-manuel `
  --run-id manual `
  --market cd `
  --reset

docker compose cp .\docs\examples\demo_labels_manual.csv `
  backend:/tmp/demo_labels_manual.csv
```

Tester le dry-run :

```powershell
docker compose exec backend python scripts/import_pilot_labels.py `
  --tenant demo-manuel `
  --csv /tmp/demo_labels_manual.csv
```

Résultat attendu avant application : 9 labels valides, 9 correspondances et
aucune écriture en base.

Appliquer l'import :

```powershell
docker compose exec backend python scripts/import_pilot_labels.py `
  --tenant demo-manuel `
  --csv /tmp/demo_labels_manual.csv `
  --apply
```

Ouvrir « Qualité du pilote ». Résultats attendus :

- 12 évaluations ;
- 9 transactions qualifiées, soit 75 % de couverture ;
- 4 vrais positifs ;
- 1 faux négatif ;
- 2 faux positifs ;
- 2 vrais négatifs ;
- Recall : 80 % ;
- précision : 66,7 % ;
- taux de faux positifs : 50 % ;
- avertissement d'échantillon faible, car moins de 30 qualifications.

## 9. Tester les clés API et le Swagger

1. Dans « Clés API », créer une clé de test avec le scope `predict` et une
   expiration de 30 jours.
2. Copier la valeur complète immédiatement, elle n'est plus affichée ensuite.
3. Ouvrir `https://localhost/docs/`, autoriser avec `X-API-Key`, puis exécuter
   `POST /predict` avec un payload valide.
4. Vérifier `200`, le score, la décision et les raisons.
5. Rejouer exactement le même payload : la réponse doit être servie par le
   cache d'idempotence.
6. Modifier le montant avec le même `transaction_id` : réponse `409`.
7. Remplacer `currency` par une valeur invalide : réponse `422`.
8. Revenir dans l'administration, vérifier le compteur d'utilisations, puis
   révoquer la clé.
9. Réessayer Swagger : la clé révoquée renvoie `401`.

## 10. Tester MFA

Dans « Changer mon mot de passe », configurer la MFA avec une application
TOTP compatible, saisir le code à 6 chiffres et activer.

Après déconnexion :

1. saisir e-mail et mot de passe ;
2. vérifier l'écran de vérification en deux étapes ;
3. refuser un mauvais code ;
4. se connecter avec le code valide.

## 11. Tester les contrôles d'accès

- Un utilisateur `user` ne doit pas accéder à `/admin` ni aux API
  d'administration.
- Une route `/v2/audit-logs` sans JWT doit renvoyer `401`.
- Une route `/predict` sans clé API doit renvoyer `401`.
- Toute la session doit rester en mémoire : aucun token dans `localStorage`.

## 12. Nettoyage du test

Pour repartir d'une base de démonstration propre sans supprimer le tenant :

```powershell
docker compose exec backend python scripts/seed_demo_transactions.py `
  --tenant demo-manuel `
  --run-id manual `
  --market cd `
  --reset
```

Le script ne supprime que les évaluations et compteurs Redis du tenant
`demo-manuel`.
