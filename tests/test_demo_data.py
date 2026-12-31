import sys
from pathlib import Path

import fakeredis
import pytest


BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.demo_data import (  # noqa: E402
    build_demo_payloads,
    seed_demo_transactions,
)


def test_demo_payloads_cover_legitimate_and_suspicious_patterns():
    payloads = build_demo_payloads("pytest")

    assert len(payloads) == 12
    assert {payload["currency"] for payload in payloads} == {"CDF"}
    assert {payload["country"] for payload in payloads} == {"CD"}
    assert {payload["operation_type"] for payload in payloads} == {
        "PAYIN",
        "P2P",
        "CASHOUT",
        "PAYOUT",
    }
    assert len({payload["transaction_id"] for payload in payloads}) == 12


def test_demo_payloads_support_multi_currency_sandbox_markets():
    expected = {
        "cd": ("CDF", "CD"),
        "xof": ("XOF", "SN"),
        "xaf": ("XAF", "CM"),
        "ghs": ("GHS", "GH"),
        "ngn": ("NGN", "NG"),
        "kes": ("KES", "KE"),
        "usd": ("USD", "CD"),
    }
    for market, (currency, country) in expected.items():
        payloads = build_demo_payloads("pytest", market=market)
        assert {payload["currency"] for payload in payloads} == {currency}
        assert {payload["country"] for payload in payloads} == {country}
        assert all(payload["amount"] > 0 for payload in payloads)


def test_seed_demo_transactions_is_tenant_scoped_and_idempotent(backend_app):
    redis_client = fakeredis.FakeStrictRedis(decode_responses=True)
    backend_app.redis_velocity_service.redis_client = redis_client

    with backend_app.app.app_context():
        backend_app.db.session.add(
            backend_app.Tenant(slug="demo-pytest", name="Demo pytest")
        )
        backend_app.db.session.add(
            backend_app.Tenant(slug="not-demo", name="Not demo")
        )
        backend_app.db.session.flush()
        backend_app.db.session.add(
            backend_app.FraudEvaluationV2(
                tenant_id="not-demo",
                transaction_id="not-demo-transaction",
                operation_type="P2P",
                sender_id="other-sender",
                receiver_id="other-receiver",
                agent_id=None,
                amount=1000.0,
                currency="XOF",
                balance_before=5000.0,
                sim_age_hours=100,
                device_id="other-device",
                account_profile="PARTICULIER",
                score=10,
                risk_level="LOW",
                decision="APPROVE",
                recommended_action="ALLOW",
                reasons=[],
                detectors={},
            )
        )
        backend_app.db.session.commit()

        results = seed_demo_transactions(
            predict_service=backend_app.predict_v2_service,
            db=backend_app.db,
            evaluation_model=backend_app.FraudEvaluationV2,
            tenant_slug="demo-pytest",
            run_id="pytest",
            redis_client=redis_client,
        )
        assert len(results) == 12
        decisions = {result["decision"] for result in results}
        assert "APPROVE" in decisions
        assert decisions.intersection({"REVIEW", "DECLINE"})

        seeded = backend_app.FraudEvaluationV2.query.filter_by(
            tenant_id="demo-pytest"
        ).all()
        assert len(seeded) == 12

        replayed = seed_demo_transactions(
            predict_service=backend_app.predict_v2_service,
            db=backend_app.db,
            evaluation_model=backend_app.FraudEvaluationV2,
            tenant_slug="demo-pytest",
            run_id="pytest",
            redis_client=redis_client,
        )
        assert len(replayed) == 12
        assert backend_app.FraudEvaluationV2.query.filter_by(
            tenant_id="demo-pytest"
        ).count() == 12

        seed_demo_transactions(
            predict_service=backend_app.predict_v2_service,
            db=backend_app.db,
            evaluation_model=backend_app.FraudEvaluationV2,
            tenant_slug="demo-pytest",
            run_id="pytest-reset",
            redis_client=redis_client,
            reset=True,
        )
        assert backend_app.FraudEvaluationV2.query.filter_by(
            tenant_id="demo-pytest"
        ).count() == 12
        assert backend_app.FraudEvaluationV2.query.filter_by(
            tenant_id="not-demo"
        ).count() == 1


def test_seed_demo_transactions_refuses_non_demo_tenant(backend_app):
    with backend_app.app.app_context():
        with pytest.raises(ValueError, match="demo"):
            seed_demo_transactions(
                predict_service=backend_app.predict_v2_service,
                db=backend_app.db,
                evaluation_model=backend_app.FraudEvaluationV2,
                tenant_slug="production",
                run_id="pytest",
                redis_client=fakeredis.FakeStrictRedis(
                    decode_responses=True
                ),
            )
