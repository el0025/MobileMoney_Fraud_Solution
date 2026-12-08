from conftest import ADMIN_EMAIL, TEST_PASSWORD


def test_predict_retourne_un_score_et_une_decision(client):
    login_response = client.post(
        "/login",
        json={"email": ADMIN_EMAIL, "password": TEST_PASSWORD},
    )
    assert login_response.status_code == 200
    access_token = login_response.get_json()["access_token"]

    response = client.post(
        "/v1/predict",
        headers={
            "Authorization": f"Bearer {access_token}",
            "x-api-key": "test-api-key",
        },
        json={
            "Amount": 1500,
            "Transaction_Type": "TRANSFER",
            "Origin_ID": 1001,
            "Destination_ID": 2001,
            "user_id": "client_test",
            "device_id": "pytest-device",
            "country": "SN",
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert "risk" in payload
    assert isinstance(payload["risk"]["score"], (int, float))
    assert "final_decision" in payload
    assert payload["final_decision"]["prediction"] in {
        "Fraud",
        "Suspicious",
        "Legitimate",
    }
