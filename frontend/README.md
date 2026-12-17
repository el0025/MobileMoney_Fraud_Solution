# Frontend React — Cockpit de détection de fraude

Interface React (Material UI) pour :

- le cockpit d'analyse d'une transaction Mobile Money (scénarios rapides,
  score 0-100, décision, raisons, détecteurs) ;
- l'espace administrateur (file de revue manuelle, qualification analyste,
  métriques, export).

En utilisation normale, le frontend est buildé et servi par Nginx via
`docker compose up -d --build` depuis la racine du projet.

Commandes locales optionnelles :

- `npm install`
- `npm run build`
- `npm start`
