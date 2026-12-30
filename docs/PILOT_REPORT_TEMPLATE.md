# Rapport de fin de pilote — Détection de fraude Mobile Money

## 1. Informations générales

| Champ | Valeur |
| --- | --- |
| Partenaire | `<à compléter>` |
| Tenant | `<à compléter>` |
| Période du pilote | `<date de début>` au `<date de fin>` |
| Mode | Shadow Mode non bloquant |
| Référent technique | `<nom>` |
| Référent fraude | `<nom>` |

## 2. Volumétrie

| Indicateur | Valeur |
| --- | ---: |
| Transactions reçues | `<nombre>` |
| Transactions évaluées | `<nombre>` |
| Taux d'erreur HTTP | `<pourcentage>` |
| Décisions APPROVE | `<nombre>` |
| Décisions REVIEW | `<nombre>` |
| Décisions DECLINE | `<nombre>` |
| Transactions qualifiées | `<nombre>` |
| Couverture des qualifications | `<pourcentage>` |

## 3. Qualité de détection

| Indicateur | Valeur | Commentaire |
| --- | ---: | --- |
| Vrais positifs | `<nombre>` | |
| Faux négatifs | `<nombre>` | |
| Vrais négatifs | `<nombre>` | |
| Faux positifs | `<nombre>` | |
| Recall | `<pourcentage>` | |
| Précision | `<pourcentage>` | |
| Taux de faux positifs | `<pourcentage>` | |

Préciser la méthode de qualification utilisée :

`<analyste plateforme, partenaire, import CSV, échantillon>`

## 4. Performance et exploitation

| Indicateur | Résultat | Cible |
| --- | ---: | ---: |
| Latence p50 | `<ms>` | — |
| Latence p95 | `<ms>` | `≤ 80 ms` |
| Latence p99 | `<ms>` | — |
| Disponibilité | `<pourcentage>` | `<cible>` |
| Incidents | `<nombre>` | `0 critique` |
| Alertes de revue manuelle | `<nombre>` | `<capacité>` |

## 5. Analyse par scénario

| Scénario | Volume | Alertes | Confirmées | Faux positifs |
| --- | ---: | ---: | ---: | ---: |
| Passage éclair après dépôt | | | | |
| SIM swap / détournement | | | | |
| Ingénierie sociale | | | | |
| Collusion agent | | | | |
| Activité légitime | | | | |

## 6. Calibrage proposé

Lister les seuils à ajuster, la justification métier et l'impact attendu :

1. `<seuil>` — `<justification>` — `<impact>`
2. `<seuil>` — `<justification>` — `<impact>`
3. `<seuil>` — `<justification>` — `<impact>`

## 7. Charge de revue

- décisions `REVIEW` par jour : `<nombre>` ;
- temps moyen de qualification : `<minutes>` ;
- capacité opérationnelle du partenaire : `<nombre/jour>` ;
- recommandation d'automatisation ou d'escalade : `<texte>`.

## 8. Sécurité et conformité

- incidents de sécurité : `<aucun / description>` ;
- accès révoqués en fin de pilote : `<oui/non>` ;
- sauvegarde et restauration vérifiées : `<oui/non>` ;
- données supprimées ou conservées selon la politique : `<détail>`.

## 9. Décision

- [ ] Poursuite vers une production progressive
- [ ] Poursuite avec calibrage complémentaire
- [ ] Arrêt du pilote

Justification :

`<analyse factuelle>`

## 10. Validation

| Rôle | Nom | Date | Signature |
| --- | --- | --- | --- |
| Fournisseur | | | |
| Partenaire technique | | | |
| Partenaire fraude | | | |
