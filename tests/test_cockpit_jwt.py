import datetime

import jwt


JWT_SECRET = "test-jwt-secret-with-at-least-32-bytes"


def _payload(transaction_id="txn-cockpit-001"):
    return {
        "transaction_id": transaction_id,
        "operation_type": "P2P",
        "sender_id": "221000000001",
        "receiver_id": "221000000002",
        "agent_id": None,
        "amount": 5000.0,
        "balance_before": 12000.0,
        "sim_age_hours": 48,
        "device_id": "device-123",
        "account_profile": "PARTICULIER",
        "is_new_beneficiary": False,
        "currency": "XOF",
    }


def _make_token(token_type):
    return jwt.encode(
        {
            "type": token_type,
            "email": "user@test.local",
            "role": "user",
            "tenant_id": 1,
            "exp": datetime.datetime.now(datetime.UTC)
            + datetime.timedelta(minutes=15),
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def test_cockpit_predict_requires_access_token(client):
    response = client.post(
        "/v2/cockpit/predict",
        json=_payload(),
    )
    assert response.status_code == 401


def test_cockpit_predict_rejects_refresh_token(client):
    refresh_token = _make_token("refresh")
    response = client.post(
        "/v2/cockpit/predict",
        headers={"Authorization": f"Bearer {refresh_token}"},
        json=_payload(),
    )
    assert response.status_code == 401


def test_cockpit_predict_accepts_user_access_token_without_api_key(
    client,
    user_token,
):
    response = client.post(
        "/v2/cockpit/predict",
        headers={"Authorization": f"Bearer {user_token}"},
        json=_payload(),
    )

    assert response.status_code == 200
    body = response.get_json()
    assert body["schema_version"] == "2.0"
    assert body["transaction_id"] == "txn-cockpit-001"
    assert "score" in body
    assert "decision" in body
    assert set(body["detectors"]) == {
        "pass_through",
        "sim_swap",
        "social_engineering",
        "agent_collusion",
    }


def test_cockpit_predict_persists_under_user_tenant(
    backend_app,
    client,
    user_token,
):
    response = client.post(
        "/v2/cockpit/predict",
        headers={"Authorization": f"Bearer {user_token}"},
        json=_payload("txn-cockpit-persisted"),
    )
    assert response.status_code == 200

    with backend_app.app.app_context():
        evaluation = backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="txn-cockpit-persisted"
        ).first()
    assert evaluation is not None
    assert evaluation.tenant_id == "default"


def test_b2b_predict_still_requires_api_key(client):
    response = client.post(
        "/predict",
        json=_payload("txn-b2b-without-key"),
    )
    assert response.status_code == 401


def test_cockpit_and_b2b_share_validation_rules(client, user_token):
    invalid = _payload("txn-cockpit-invalid")
    invalid["amount"] = 0

    cockpit_response = client.post(
        "/v2/cockpit/predict",
        headers={"Authorization": f"Bearer {user_token}"},
        json=invalid,
    )
    b2b_response = client.post(
        "/predict",
        headers={"x-api-key": "test-api-key"},
        json=invalid,
    )

    assert cockpit_response.status_code == 422
    assert b2b_response.status_code == 422
    assert cockpit_response.get_json()["error"] == "validation_failed"
    assert b2b_response.get_json()["error"] == "validation_failed"
