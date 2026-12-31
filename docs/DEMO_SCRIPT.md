# Scénario de démonstration commerciale

## 1. Préparation

Préparer un environnement de démonstration séparé de la production.

Créer le tenant :

```powershell
docker compose exec backend python scripts/provision_tenant.py `
  --slug demo-client `
  --name "Démonstration partenaire" `
  --admin-email demo-admin@demo.local
```

Changer le mot de passe temporaire, activer la MFA, puis générer les
transactions :

```powershell
docker compose exec backend python scripts/seed_demo_transactions.py `
  --tenant demo-client `
  --market cd `
  --reset
```

Le pack `cd` est le jeu par défaut du pilote RDC en `CDF`. Les packs `xof`,
`xaf`, `ghs`, `ngn`, `kes` et `usd` sont disponibles pour le sandbox public.

Avant l'appel :

- vérifier `https://<domaine>/system/health` ;
- se connecter avec le compte de démonstration ;
- masquer les numéros réels et ne jamais présenter les secrets de production.

## 2. Ouverture — 1 minute

Présenter le problème traité :

- fraude Mobile Money sur `PAYIN`, `P2P`, `PAYOUT` et `CASHOUT` ;
- nécessité de décisions rapides, explicables et auditables ;
- objectif du pilote : mesurer la qualité sans bloquer le flux partenaire.

## 3. Cockpit de scoring — 4 minutes

1. Ouvrir le simulateur Mobile Money.
2. Montrer les quatre scénarios rapides.
3. Lancer « Légitime (P2P) » :
   - décision `APPROVE` ;
   - score faible ;
   - aucun signal important.
4. Lancer « Pass-through » :
   - détecteur transit éclair déclenché ;
   - raisons lisibles ;
   - action recommandée.
5. Lancer « SIM Swap critique » :
   - combinaison de signaux télécom et comportement ;
   - décision `DECLINE` ou `REVIEW` selon les compteurs.
6. Lancer « Ingénierie sociale » :
   - nouveau bénéficiaire, solde vidé et contexte nocturne.

Message à retenir : chaque décision est explicable par des signaux métier, pas
par une boîte noire.

## 4. Administration et revue — 3 minutes

1. Ouvrir la file de revue manuelle.
2. Qualifier un scénario comme fraude confirmée et un autre comme faux positif.
3. Ouvrir le journal d'audit et montrer l'événement `transaction.reviewed`.
4. Montrer la gestion des clés API :
   - scope `predict` ;
   - expiration ;
   - compteur d'utilisation ;
   - révocation.

## 5. Qualité du pilote — 2 minutes

Ouvrir la page « Qualité du pilote ». Expliquer :

- le Recall mesure les fraudes confirmées effectivement détectées ;
- le taux de faux positifs mesure les clients légitimes alertés ;
- la couverture indique la proportion de transactions réellement qualifiées ;
- aucun ratio n'est présenté comme fiable sous 30 qualifications.

Insister sur le fait que les chiffres de démonstration servent à montrer la
méthode de mesure, pas à garantir une performance commerciale.

## 6. Sécurité et industrialisation — 2 minutes

Présenter :

- JWT et refresh token HttpOnly ;
- MFA et SSO OIDC ;
- isolation multi-tenant ;
- rayonnement des clés et journal d'audit ;
- sauvegardes, restauration, rétention et logs corrélés ;
- documentation OpenAPI et Shadow Mode.

## 7. Clôture — 2 minutes

Proposer la suite :

- périmètre du pilote de 14 jours ;
- échantillon de trafic ;
- référent technique et référent fraude ;
- format de transmission des fraudes confirmées ;
- date de lancement.

Ne pas promettre de taux de détection avant d'avoir mesuré les résultats sur
les données du partenaire.

## 8. Réinitialisation après démonstration

```powershell
docker compose exec backend python scripts/seed_demo_transactions.py `
  --tenant demo-client `
  --market cd `
  --reset
```

Le script ne supprime que les évaluations et compteurs Redis du tenant dont le
slug commence par `demo`.
