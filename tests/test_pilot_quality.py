import sys
from pathlib import Path

import bcrypt


BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.pilot_quality import compute_pilot_quality  # noqa: E402


def _evaluation(backend_app, tenant_id, transaction_id, decision, verdict=None):
    return backend_app.FraudEvaluationV2(
        tenant_id=tenant_id,
        transaction_id=transaction_id,
        operation_type="P2P",
        sender_id="quality-sender",
        receiver_id="quality-receiver",
        agent_id=None,
        amount=1000.0,
        currency="XOF",
        balance_before=5000.0,
        sim_age_hours=100,
        device_id="quality-device",
        account_profile="PARTICULIER",
        score=10 if decision == "APPROVE" else 70,
        risk_level="LOW" if decision == "APPROVE" else "HIGH",
        decision=decision,
        recommended_action=(
            "ALLOW" if decision == "APPROVE" else "STEP_UP"
        ),
        reasons=[],
        detectors={},
        analyst_verdict=verdict,
    )


def _tenant_admin(backend_app, slug, email):
    password = "TestPassword123!"
    with backend_app.app.app_context():
        tenant = backend_app.Tenant(slug=slug, name=slug)
        backend_app.db.session.add(tenant)
        backend_app.db.session.flush()
        backend_app.db.session.add(
            backend_app.User(
                tenant_id=tenant.id,
                email=email,
                password_hash=bcrypt.hashpw(
                    password.encode(),
                    bcrypt.gensalt(),
                ).decode(),
                role="admin",
                is_active=True,
            )
        )
        backend_app.db.session.commit()
    return password


def test_quality_confusion_matrix_and_rates():
    rows = [
        ("APPROVE", "CONFIRMED_FRAUD"),
        ("REVIEW", "CONFIRMED_FRAUD"),
        ("DECLINE", "CONFIRMED_FRAUD"),
        ("REVIEW", "FALSE_POSITIVE"),
        ("APPROVE", "FALSE_POSITIVE"),
        ("APPROVE", "FALSE_POSITIVE"),
        ("DECLINE", None),
        ("APPROVE", None),
    ]

    report = compute_pilot_quality(rows, tenant_id="demo")

    assert report["total_evaluated"] == 8
    assert report["labeled"] == 6
    assert report["unlabeled"] == 2
    assert report["labeled_coverage"] == 0.75
    assert report["confusion_matrix"] == {
        "true_positive": 2,
        "false_negative": 1,
        "false_positive": 1,
        "true_negative": 2,
    }
    assert report["metrics"]["recall"] == 0.6667
    assert report["metrics"]["precision"] == 0.6667
    assert report["metrics"]["false_positive_rate"] == 0.3333
    assert report["sample"]["sufficient"] is False
    assert "Échantillon faible" in report["sample"]["warning"]


def test_quality_handles_empty_sample_without_division_by_zero():
    report = compute_pilot_quality(
        [("APPROVE", None), ("REVIEW", None)],
        tenant_id="demo",
    )

    assert report["metrics"] == {
        "recall": None,
        "precision": None,
        "false_positive_rate": None,
        "specificity": None,
    }
    assert report["sample"]["sufficient"] is False
    assert "Aucune transaction qualifiée" in report["sample"]["warning"]


def test_pilot_quality_endpoint_is_admin_only_and_tenant_scoped(backend_app):
    password = _tenant_admin(
        backend_app,
        "pilot-quality-tenant",
        "pilot-quality-admin@test.local",
    )
    with backend_app.app.app_context():
        backend_app.db.session.add_all(
            [
                _evaluation(
                    backend_app,
                    "pilot-quality-tenant",
                    "quality-tp",
                    "REVIEW",
                    "CONFIRMED_FRAUD",
                ),
                _evaluation(
                    backend_app,
                    "pilot-quality-tenant",
                    "quality-tn",
                    "APPROVE",
                    "FALSE_POSITIVE",
                ),
                _evaluation(
                    backend_app,
                    "other-quality-tenant",
                    "quality-other",
                    "DECLINE",
                    "CONFIRMED_FRAUD",
                ),
            ]
        )
        backend_app.db.session.commit()

    client = backend_app.app.test_client()
    login = client.post(
        "/login",
        json={"email": "pilot-quality-admin@test.local", "password": password},
    )
    assert login.status_code == 200
    headers = {
        "Authorization": f"Bearer {login.get_json()['access_token']}"
    }

    response = client.get("/v2/pilot/quality", headers=headers)
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["tenant_id"] == "pilot-quality-tenant"
    assert payload["total_evaluated"] == 2
    assert payload["labeled"] == 2
    assert payload["confusion_matrix"]["true_positive"] == 1
    assert payload["confusion_matrix"]["true_negative"] == 1

    user_login = client.post(
        "/login",
        json={
            "email": "user@test.local",
            "password": "TestPassword123!",
        },
    )
    denied = client.get(
        "/v2/pilot/quality",
        headers={
            "Authorization": (
                f"Bearer {user_login.get_json()['access_token']}"
            )
        },
    )
    assert denied.status_code == 403


def test_operational_metrics_serialize_unlabeled_verdicts(backend_app):
    password = _tenant_admin(
        backend_app,
        "pilot-metrics-tenant",
        "pilot-metrics-admin@test.local",
    )
    with backend_app.app.app_context():
        backend_app.db.session.add_all(
            [
                _evaluation(
                    backend_app,
                    "pilot-metrics-tenant",
                    "metrics-unlabeled",
                    "APPROVE",
                    None,
                ),
                _evaluation(
                    backend_app,
                    "pilot-metrics-tenant",
                    "metrics-labeled",
                    "DECLINE",
                    "CONFIRMED_FRAUD",
                ),
            ]
        )
        backend_app.db.session.commit()

    client = backend_app.app.test_client()
    login = client.post(
        "/login",
        json={
            "email": "pilot-metrics-admin@test.local",
            "password": password,
        },
    )
    headers = {
        "Authorization": f"Bearer {login.get_json()['access_token']}"
    }
    response = client.get("/v2/metrics", headers=headers)

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["total"] == 2
    assert payload["analyst_verdicts"] == {
        "UNLABELED": 1,
        "CONFIRMED_FRAUD": 1,
    }
