# Offre de pilote — Détection de fraude Mobile Money

## 1. Objet du pilote

Le pilote évalue la plateforme de détection de fraude Mobile Money en mode
Shadow Mode pendant 14 jours. Les appels à l'API sont effectués en parallèle
du flux de paiement réel, sans bloquer ni modifier la décision du partenaire.

L'objectif est de mesurer :

- la qualité de détection sur les fraudes avérées ;
- le taux de faux positifs sur les transactions légitimes ;
- la latence et la disponibilité du service ;
- la charge de revue manuelle générée ;
- les ajustements de seuils nécessaires avant une activation en production.

## 2. Périmètre technique

- Endpoint principal : `POST /predict` ou `POST /v2/predict`.
- Authentification partenaire : clé API dédiée, scope `predict`.
- Format : JSON strict, documentation OpenAPI et collection Postman fournies.
- Mode d'appel : asynchrone, fire-and-forget, timeout client recommandé 150 ms.
- Trafic cible : échantillon de 5 à 10 % du volume, à valider avec le
  partenaire.
- Données : identifiants de transaction et signaux nécessaires au scoring.

## 3. Responsabilités

### Fournisseur de la plateforme

- héberger l'environnement de pilote ;
- maintenir HTTPS, sauvegardes, supervision et journal d'audit ;
- fournir le tenant, le compte administrateur et la clé API ;
- accompagner l'intégration technique ;
- produire le rapport de fin de pilote ;
- proposer les ajustements de seuils justifiés par les résultats.

### Partenaire

- désigner un référent technique et un référent métier fraude ;
- intégrer l'appel API en mode non bloquant ;
- fournir un échantillon de trafic et les identifiants de transaction ;
- transmettre la liste des fraudes confirmées et faux positifs selon le format
  convenu ;
- ne jamais transmettre la clé API à un frontend ou une application mobile ;
- participer à la revue des résultats.

## 4. Données et confidentialité

- Aucune donnée n'est utilisée pour entraîner un modèle externe.
- Les identifiants transmis servent au scoring, à la vélocité et à la revue.
- Les journaux d'accès ne contiennent ni corps de requête, ni clé API, ni
  adresse e-mail.
- Les durées de rétention sont configurables et documentées.
- Les données de démonstration sont synthétiques ; elles ne contiennent aucune
  donnée client réelle.

## 5. Indicateurs du pilote

| Indicateur | Définition |
| --- | --- |
| Volume analysé | Nombre de transactions évaluées par l'API |
| Taux de couverture | Part des transactions disposant d'un verdict métier |
| Recall | Fraudes confirmées détectées / fraudes confirmées totales |
| Précision | Vraies alertes / alertes totales qualifiées |
| Taux de faux positifs | Clients légitimes alertés / clients légitimes qualifiés |
| Latence p95 | 95 % des appels sous ce seuil |
| Taux d'erreur | Réponses non `200` hors erreurs de payload du partenaire |
| Charge de revue | Nombre de décisions `REVIEW` à qualifier |

Les ratios ne sont interprétés qu'avec leur volume de qualifications. Un
échantillon inférieur à 30 transactions qualifiées est signalé comme
insuffisant.

## 6. Livrables

- environnement de démonstration et tenant de pilote ;
- clé API à scope `predict` avec expiration ;
- accès au cockpit et à la file de revue ;
- documentation d'intégration OpenAPI et Postman ;
- rapport de fin de pilote ;
- recommandations de calibrage et décision go/no-go.

## 7. Calendrier indicatif

| Jalon | Contenu |
| --- | --- |
| J-10 | Cadrage, domaine, serveur, certificat et secrets |
| J-5 | Tenant, comptes, clé API et tests techniques |
| J-3 | Validation de l'intégration partenaire et des données |
| J-1 | Test de bout en bout et validation Shadow Mode |
| J0 | Début de la collecte sur 14 jours |
| J14 | Clôture, qualification des labels et rapport |

## 8. Conditions commerciales

Le pilote fait l'objet d'un forfait d'accompagnement distinct de l'abonnement
de production. Le montant, les limites de volume, les conditions de paiement
et la durée de validité de l'offre sont à compléter avant transmission :

- forfait pilote : `<montant>` ;
- volume inclus : `<volume>` ;
- abonnement cible après pilote : `<offre>` ;
- validité de l'offre : `<durée>`.

## 9. Critères go / no-go

Le passage en production est recommandé lorsque :

- le service respecte le taux de disponibilité et la cible de latence ;
- le Recall et le taux de faux positifs sont acceptés par l'équipe fraude ;
- la charge de revue est compatible avec les capacités opérationnelles ;
- aucun incident critique de sécurité ou de confidentialité n'est survenu ;
- les obligations de sauvegarde, rétention et support sont validées.

## 10. Documents associés

- [Guide Shadow Mode](SHADOW_MODE_GUIDE.md)
- [Synthèse sécurité](SECURITY_SUMMARY.md)
- [Scénario de démonstration](DEMO_SCRIPT.md)
- [Modèle de rapport](PILOT_REPORT_TEMPLATE.md)
- [Onboarding technique](PILOT_ONBOARDING.md)
