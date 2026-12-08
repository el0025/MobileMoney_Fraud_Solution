import datetime

import jwt


JWT_SECRET = "test-jwt-secret-with-at-least-32-bytes"
API_KEY = "test-api-key"


def _api_headers(token=None):
    headers = {"x-api-key": API_KEY}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _base_payload():
    return {
        "transaction_id": "txn-v2-001",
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
        "country": "SN",
    }


def _make_token(token_type, role="admin"):
    return jwt.encode(
        {
            "type": token_type,
            "email": "admin@test.local",
            "role": role,
            "exp": datetime.datetime.now(datetime.UTC)
            + datetime.timedelta(minutes=15),
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def test_v2_predict_nominal(backend_app):
    response = backend_app.app.test_client().post(
        "/v2/predict",
        headers=_api_headers(),
        json=_base_payload(),
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["transaction_id"] == "txn-v2-001"
    assert payload["score"] < 45
    assert payload["risk_level"] == "LOW"
    assert payload["decision"] == "APPROVE"
    assert payload["recommended_action"] == "ALLOW"
    assert payload["schema_version"] == "2.0"
    assert set(payload["detectors"]) == {
        "pass_through",
        "sim_swap",
        "social_engineering",
        "agent_collusion",
    }


def test_v2_predict_requires_transaction_id(backend_app):
    payload = _base_payload()
    payload.pop("transaction_id")

    response = backend_app.app.test_client().post(
        "/v2/predict",
        headers=_api_headers(),
        json=payload,
    )

    assert response.status_code == 422
    assert response.get_json()["error"] == "validation_failed"


def test_v2_predict_requires_receiver_id_for_p2p(backend_app):
    payload = _base_payload()
    payload["receiver_id"] = None

    response = backend_app.app.test_client().post(
        "/v2/predict",
        headers=_api_headers(),
        json=payload,
    )

    assert response.status_code == 422


def test_v2_predict_requires_agent_id_for_cashout(backend_app):
    payload = _base_payload()
    payload["operation_type"] = "CASHOUT"
    payload["agent_id"] = None
    payload["receiver_id"] = None

    response = backend_app.app.test_client().post(
        "/v2/predict",
        headers=_api_headers(),
        json=payload,
    )

    assert response.status_code == 422


def test_v2_predict_rejects_non_positive_amount(backend_app):
    payload = _base_payload()
    payload["amount"] = 0

    response = backend_app.app.test_client().post(
        "/v2/predict",
        headers=_api_headers(),
        json=payload,
    )

    assert response.status_code == 422


def test_v2_predict_rejects_boolean_sim_age(backend_app):
    payload = _base_payload()
    payload["sim_age_hours"] = True

    response = backend_app.app.test_client().post(
        "/v2/predict",
        headers=_api_headers(),
        json=payload,
    )

    assert response.status_code == 422


def test_v2_predict_rejects_invalid_currency(backend_app):
    payload = _base_payload()
    payload["currency"] = "xof"

    response = backend_app.app.test_client().post(
        "/v2/predict",
        headers=_api_headers(),
        json=payload,
    )

    assert response.status_code == 422


def test_access_token_is_accepted_on_api_route(backend_app):
    access_token = _make_token("access")
    response = backend_app.app.test_client().get(
        "/users",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200


def test_refresh_token_is_rejected_on_api_route(backend_app):
    refresh_token = _make_token("refresh")
    response = backend_app.app.test_client().get(
        "/users",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )

    assert response.status_code == 401


def test_access_token_is_rejected_on_refresh_route(backend_app):
    access_token = _make_token("access")
    response = backend_app.app.test_client().post(
        "/refresh",
        json={"refresh_token": access_token},
    )

    assert response.status_code == 401


def test_refresh_route_returns_typed_access_token(backend_app):
    refresh_token = _make_token("refresh")
    response = backend_app.app.test_client().post(
        "/refresh",
        json={"refresh_token": refresh_token},
    )

    assert response.status_code == 200
    decoded = jwt.decode(
        response.get_json()["access_token"],
        JWT_SECRET,
        algorithms=["HS256"],
    )
    assert decoded["type"] == "access"
