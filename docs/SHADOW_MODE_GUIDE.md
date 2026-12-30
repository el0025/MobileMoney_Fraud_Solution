# Guide d'intégration Shadow Mode

## Principe

Le Shadow Mode consiste à appeler `POST /predict` en parallèle du flux de
paiement réel, sans bloquer ce flux. L'appel doit être asynchrone,
fire-and-forget, avec un timeout client strict de **150 ms**.

Le résultat n'est pas utilisé pour bloquer la transaction pendant le pilote.
Il sert uniquement à mesurer les performances et la qualité de détection.

## Authentification et scopes

Chaque appel utilise une clé API partenaire dans le header `X-API-Key`.
La clé doit posséder le scope `predict` et ne jamais être exposée dans une
application mobile, un frontend ou un journal applicatif. Une clé expirée
est refusée (`401`) et une clé sans scope `predict` reçoit `403`.

## Idempotence

Chaque tentative doit utiliser un `transaction_id` unique. Si le même identifiant
est renvoyé avec un payload identique, le service renvoie la réponse en cache.
Si le payload diffère, le service renvoie **409 Conflict**.

## Codes HTTP

- `200` : décision retournée ;
- `401` : clé API manquante ou invalide ;
- `403` : scope API insuffisant ;
- `409` : conflit d'idempotence ;
- `422` : erreur de validation du payload ;
- `429` : trop de requêtes.

## Exemple cURL

```bash
curl -X POST "https://api.exemple-client.com/predict" \
  -H "X-API-Key: VOTRE_CLE" \
  -H "Content-Type: application/json" \
  -d '{
    "transaction_id": "txn-123",
    "operation_type": "P2P",
    "sender_id": "sender-1",
    "receiver_id": "receiver-1",
    "amount": 1000,
    "balance_before": 50000,
    "sim_age_hours": 100,
    "device_id": "device-1",
    "account_profile": "PARTICULIER",
    "is_new_beneficiary": false,
    "currency": "XOF"
  }'
```

## Exemple Python

```python
import threading
import requests

def shadow_predict(payload):
    try:
        requests.post(
            "https://api.exemple-client.com/predict",
            headers={"X-API-Key": "VOTRE_CLE"},
            json=payload,
            timeout=0.150,
        )
    except Exception:
        pass

threading.Thread(target=shadow_predict, args=(payload,)).start()
```

## Exemple Node.js

```js
fetch("https://api.exemple-client.com/predict", {
  method: "POST",
  headers: {
    "X-API-Key": "VOTRE_CLE",
    "Content-Type": "application/json",
  },
  body: JSON.stringify(payload),
  signal: AbortSignal.timeout(150),
}).catch(() => {});
```

## Grille d'évaluation du pilote sur 14 jours

- volume total de transactions analysées ;
- latence p95 mesurée côté partenaire ;
- Recall sur les fraudes avérées ;
- taux de faux positifs sur les clients légitimes ;
- volume estimé de revue manuelle générée par les décisions `REVIEW`.

## Voir aussi

- [Onboarding pilote](PILOT_ONBOARDING.md) : attribution des clés API par
  tenant, checklist de démarrage et critères go/no-go.
