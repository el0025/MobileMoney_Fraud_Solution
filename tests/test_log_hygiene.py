import logging


def _payload(transaction_id="txn-log-hygiene"):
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


def test_login_failure_does_not_log_email(client, caplog):
    with caplog.at_level(logging.WARNING):
        response = client.post(
            "/login",
            json={"email": "nobody@example.com", "password": "wrong-password"},
        )

    assert response.status_code == 401
    assert "nobody@example.com" not in caplog.text
    assert "[LOGIN FAILED]" in caplog.text
    assert "user=" in caplog.text


def test_review_does_not_log_email(backend_app, admin_token, caplog):
    client = backend_app.app.test_client()
    evaluation = client.post(
        "/v2/predict",
        headers={"x-api-key": "test-api-key"},
        json=_payload(),
    )
    assert evaluation.status_code == 200

    with caplog.at_level(logging.INFO):
        review = client.patch(
            "/v2/transactions/txn-log-hygiene/review",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"analyst_verdict": "CONFIRMED_FRAUD"},
        )

    assert review.status_code == 200
    assert "admin@test.local" not in caplog.text
    assert "reviewer=" in caplog.text
