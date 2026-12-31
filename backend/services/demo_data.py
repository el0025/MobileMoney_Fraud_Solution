"""Deterministic Mobile Money demo scenarios evaluated by the real pipeline."""

from __future__ import annotations

import datetime
import re

from services.fraud_detectors import get_currency_thresholds


RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
DEMO_TENANT_PATTERN = re.compile(r"^demo(?:-[a-z0-9-]+)?$")
MARKET_CONFIGS = {
    "cd": {"currency": "CDF", "country": "CD"},
    "xof": {"currency": "XOF", "country": "SN"},
    "xaf": {"currency": "XAF", "country": "CM"},
    "ghs": {"currency": "GHS", "country": "GH"},
    "ngn": {"currency": "NGN", "country": "NG"},
    "kes": {"currency": "KES", "country": "KE"},
    "usd": {"currency": "USD", "country": "CD"},
}


def validate_demo_identity(tenant_slug, run_id):
    if not DEMO_TENANT_PATTERN.fullmatch(tenant_slug or ""):
        raise ValueError(
            "Le tenant de démonstration doit commencer par 'demo' "
            "(exemple : demo-client)."
        )
    if not RUN_ID_PATTERN.fullmatch(run_id or ""):
        raise ValueError(
            "run_id doit contenir uniquement lettres, chiffres, _ ou - "
            "sur 32 caractères maximum."
        )


def _rounding_step(high_amount):
    if high_amount >= 1_000_000:
        return 1_000
    if high_amount >= 100_000:
        return 100
    if high_amount >= 10_000:
        return 10
    return 1


def _scale_amount(base_amount, high_amount):
    scaled = float(base_amount) * float(high_amount) / 150_000.0
    step = _rounding_step(float(high_amount))
    return round(scaled / step) * step


def _payload(
    *,
    transaction_id,
    operation_type,
    sender_id,
    device_id,
    amount,
    balance_before,
    sim_age_hours,
    occurred_at,
    receiver_id=None,
    agent_id=None,
    account_profile="PARTICULIER",
    is_new_beneficiary=False,
    currency="CDF",
    country="CD",
):
    return {
        "transaction_id": transaction_id,
        "operation_type": operation_type,
        "sender_id": sender_id,
        "receiver_id": receiver_id,
        "agent_id": agent_id,
        "amount": float(amount),
        "balance_before": float(balance_before),
        "sim_age_hours": int(sim_age_hours),
        "device_id": device_id,
        "account_profile": account_profile,
        "is_new_beneficiary": bool(is_new_beneficiary),
        "currency": currency,
        "occurred_at": occurred_at.isoformat(),
        "country": country,
    }


def build_demo_payloads(run_id, base_time=None, market="cd"):
    """Return a deterministic set of legitimate and suspicious scenarios."""
    market_key = str(market or "").strip().lower()
    if market_key not in MARKET_CONFIGS:
        raise ValueError(
            "Marché inconnu. Valeurs acceptées : "
            + ", ".join(sorted(MARKET_CONFIGS))
        )
    market_config = MARKET_CONFIGS[market_key]
    currency = market_config["currency"]
    country = market_config["country"]
    thresholds = get_currency_thresholds(currency)
    high_amount = thresholds["high_amount"]

    base = base_time or datetime.datetime.now(
        datetime.UTC
    ).replace(hour=2, minute=0, second=0, microsecond=0)
    prefix = f"demo-{run_id}"

    def tx(number):
        return f"{prefix}-tx-{number:02d}"

    def when(minutes):
        return base + datetime.timedelta(minutes=minutes)

    def scenario_payload(**kwargs):
        kwargs["amount"] = _scale_amount(kwargs["amount"], high_amount)
        kwargs["balance_before"] = _scale_amount(
            kwargs["balance_before"],
            high_amount,
        )
        return _payload(
            currency=currency,
            country=country,
            **kwargs,
        )

    payloads = [
        scenario_payload(
            transaction_id=tx(1),
            operation_type="PAYIN",
            sender_id=f"{prefix}-sender-01",
            device_id=f"{prefix}-device-01",
            amount=50_000,
            balance_before=10_000,
            sim_age_hours=2_000,
            occurred_at=when(0),
        ),
        scenario_payload(
            transaction_id=tx(2),
            operation_type="P2P",
            sender_id=f"{prefix}-sender-02",
            receiver_id=f"{prefix}-receiver-02",
            device_id=f"{prefix}-device-02",
            amount=15_000,
            balance_before=120_000,
            sim_age_hours=2_400,
            occurred_at=when(1),
        ),
        scenario_payload(
            transaction_id=tx(3),
            operation_type="P2P",
            sender_id=f"{prefix}-merchant-03",
            receiver_id=f"{prefix}-client-03",
            device_id=f"{prefix}-device-03",
            amount=50_000,
            balance_before=500_000,
            sim_age_hours=1_000,
            account_profile="COMMERCANT",
            is_new_beneficiary=True,
            occurred_at=when(2),
        ),
        scenario_payload(
            transaction_id=tx(4),
            operation_type="PAYIN",
            sender_id=f"{prefix}-sender-04",
            device_id=f"{prefix}-device-04",
            amount=200_000,
            balance_before=10_000,
            sim_age_hours=24,
            occurred_at=when(10),
        ),
        scenario_payload(
            transaction_id=tx(5),
            operation_type="CASHOUT",
            sender_id=f"{prefix}-sender-04",
            agent_id="AGT-DEMO-PASS",
            device_id=f"{prefix}-device-04",
            amount=195_000,
            balance_before=200_000,
            sim_age_hours=24,
            is_new_beneficiary=True,
            occurred_at=when(15),
        ),
        scenario_payload(
            transaction_id=tx(6),
            operation_type="P2P",
            sender_id=f"{prefix}-sender-05",
            receiver_id=f"{prefix}-receiver-05a",
            device_id=f"{prefix}-device-05",
            amount=40_000,
            balance_before=200_000,
            sim_age_hours=1_800,
            is_new_beneficiary=True,
            occurred_at=when(20),
        ),
        scenario_payload(
            transaction_id=tx(7),
            operation_type="P2P",
            sender_id=f"{prefix}-sender-05",
            receiver_id=f"{prefix}-receiver-05b",
            device_id=f"{prefix}-device-05",
            amount=160_000,
            balance_before=170_000,
            sim_age_hours=1_800,
            is_new_beneficiary=True,
            occurred_at=when(25),
        ),
        scenario_payload(
            transaction_id=tx(8),
            operation_type="PAYOUT",
            sender_id=f"{prefix}-sender-06",
            receiver_id=f"{prefix}-receiver-06",
            agent_id="AGT-DEMO-SIM",
            device_id=f"{prefix}-device-06",
            amount=350_000,
            balance_before=400_000,
            sim_age_hours=6,
            is_new_beneficiary=True,
            occurred_at=when(30),
        ),
    ]

    for index in range(4):
        payloads.append(
            scenario_payload(
                transaction_id=tx(9 + index),
                operation_type="CASHOUT",
                sender_id=f"{prefix}-sender-{7 + index:02d}",
                agent_id="AGT-DEMO-COLLUSION",
                device_id=f"{prefix}-device-{7 + index:02d}",
                amount=125_000,
                balance_before=130_000,
                sim_age_hours=720,
                occurred_at=when(40 + index),
            )
        )

    return payloads


def seed_demo_transactions(
    *,
    predict_service,
    db,
    evaluation_model,
    tenant_slug,
    run_id,
    redis_client,
    reset=False,
    base_time=None,
    market="cd",
):
    validate_demo_identity(tenant_slug, run_id)

    if reset:
        evaluation_model.query.filter_by(tenant_id=tenant_slug).delete(
            synchronize_session=False
        )
        db.session.commit()
        db.session.expunge_all()
        keys = list(
            redis_client.scan_iter(
                match=f"tenant:{tenant_slug}:*",
                count=500,
            )
        )
        if keys:
            redis_client.delete(*keys)

    results = []
    for payload in build_demo_payloads(
        run_id,
        base_time=base_time,
        market=market,
    ):
        response, status_code = predict_service.evaluate(
            payload,
            tenant_id=tenant_slug,
        )
        if status_code != 200:
            raise RuntimeError(
                f"Échec du scénario {payload['transaction_id']} "
                f"(HTTP {status_code}) : {response}"
            )
        results.append(
            {
                "transaction_id": response["transaction_id"],
                "decision": response["decision"],
                "score": response["score"],
                "risk_level": response["risk_level"],
            }
        )
    return results
