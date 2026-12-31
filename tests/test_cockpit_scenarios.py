import fakeredis


def _headers(user_token):
    return {"Authorization": f"Bearer {user_token}"}


def test_cockpit_pass_through_requires_and_uses_preceding_payin(
    backend_app,
    user_token,
):
    backend_app.redis_velocity_service.redis_client = (
        fakeredis.FakeStrictRedis(decode_responses=True)
    )
    client = backend_app.app.test_client()

    payin = client.post(
        "/v2/cockpit/predict",
        headers=_headers(user_token),
        json={
            "transaction_id": "scenario-pass-payin",
            "operation_type": "PAYIN",
            "sender_id": "22501020314",
            "receiver_id": None,
            "agent_id": None,
            "amount": 1300000,
            "balance_before": 100000,
            "sim_age_hours": 24,
            "device_id": "DEV_DEMO_PASS",
            "account_profile": "PARTICULIER",
            "is_new_beneficiary": False,
            "currency": "CDF",
            "country": "CD",
        },
    )
    assert payin.status_code == 200

    cashout = client.post(
        "/v2/cockpit/predict",
        headers=_headers(user_token),
        json={
            "transaction_id": "scenario-pass-cashout",
            "operation_type": "CASHOUT",
            "sender_id": "22501020314",
            "receiver_id": None,
            "agent_id": "AGT_09",
            "amount": 1250000,
            "balance_before": 1300000,
            "sim_age_hours": 24,
            "device_id": "DEV_DEMO_PASS",
            "account_profile": "PARTICULIER",
            "is_new_beneficiary": True,
            "currency": "CDF",
            "country": "CD",
        },
    )

    assert cashout.status_code == 200
    payload = cashout.get_json()
    assert payload["decision"] == "DECLINE"
    assert payload["detectors"]["pass_through"]["triggered"] is True
    assert "RAPID_CASHOUT_AFTER_PAYIN" in payload["detectors"][
        "pass_through"
    ]["signals"]
    assert any(
        reason["code"] == "RAPID_CASHOUT_AFTER_PAYIN"
        for reason in payload["reasons"]
    )


def test_cockpit_accepts_cdf_currency(backend_app, user_token):
    backend_app.redis_velocity_service.redis_client = (
        fakeredis.FakeStrictRedis(decode_responses=True)
    )
    response = backend_app.app.test_client().post(
        "/v2/cockpit/predict",
        headers=_headers(user_token),
        json={
            "transaction_id": "scenario-cdf",
            "operation_type": "P2P",
            "sender_id": "cdf-sender",
            "receiver_id": "cdf-receiver",
            "agent_id": None,
            "amount": 1500000,
            "balance_before": 4000000,
            "sim_age_hours": 500,
            "device_id": "CDF-DEVICE",
            "account_profile": "PARTICULIER",
            "is_new_beneficiary": False,
            "currency": "CDF",
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["schema_version"] == "2.0"
    assert payload["decision"] in {"APPROVE", "REVIEW", "DECLINE"}
