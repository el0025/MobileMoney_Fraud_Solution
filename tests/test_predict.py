def test_predict_retourne_un_score_et_une_decision(backend_app):
    payload = {
        "transaction_id": "txn-legacy-compat-v2",
        "operation_type": "P2P",
        "sender_id": "22501020304",
        "receiver_id": "22505001111",
        "agent_id": None,
        "amount": 15000.0,
        "balance_before": 120000.0,
        "sim_age_hours": 2400,
        "device_id": "DEV_ABC123",
        "account_profile": "PARTICULIER",
        "is_new_beneficiary": False,
        "currency": "XOF",
    }

    response = backend_app.app.test_client().post(
        "/predict",
        headers={"x-api-key": "test-api-key"},
        json=payload,
    )

    assert response.status_code == 200
    body = response.get_json()
    assert "score" in body
    assert "decision" in body
    assert body["score"] >= 0
