# Prototypes expérimentaux

Ce dossier isole les prototypes qui ne sont pas enregistrés dans
l'application Flask principale.

Structure :

- `backend/` : modules expérimentaux et leurs dépendances ;
- `backend/blueprints/` : factory du blueprint Flask expérimental ;
- `backend/scripts/` : scripts de génération expérimentaux ;
- `backend/power_data/` : jeux de données dérivés et résultats quantiques.

Le blueprint n'est volontairement pas enregistré par `backend/app.py`. Pour
l'activer explicitement dans un environnement expérimental :

```python
from experimental.backend.blueprints import create_experimental_blueprint

app.register_blueprint(
    create_experimental_blueprint(
        require_api_key=require_api_key,
        require_token=require_token,
        require_admin=require_admin,
    )
)
```

Les modules déplacés peuvent dépendre de chemins relatifs à
`experimental/backend`; ils doivent être exécutés depuis cet environnement ou
adaptés avant réactivation.
