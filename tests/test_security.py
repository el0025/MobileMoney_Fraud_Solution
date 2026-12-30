import fakeredis


def _login(client):
    return client.post(
        "/login",
        json={"email": "admin@test.local", "password": "TestPassword123!"},
    )


def test_rate_limit_key_uses_hashed_api_key_not_raw_secret(backend_app):
    with backend_app.app.test_request_context(
        "/predict",
        headers={"x-api-key": "test-api-key"},
    ):
        first = backend_app._rate_limit_key()
    with backend_app.app.test_request_context(
        "/predict",
        headers={"x-api-key": "test-api-key"},
    ):
        second = backend_app._rate_limit_key()

    assert first == second
    assert first.startswith("api:")
    assert "test-api-key" not in first

    with backend_app.app.test_request_context(
        "/predict",
        headers={"x-api-key": "unknown-key"},
    ):
        unknown = backend_app._rate_limit_key()
    assert not unknown.startswith("api:")


def test_login_sets_http_only_refresh_cookie(client):
    response = _login(client)
    assert response.status_code == 200
    assert "refresh_token" not in response.get_json()

    set_cookie = response.headers.get("Set-Cookie", "")
    assert "refresh_token=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie


def test_refresh_reads_cookie_and_rotates_token(client):
    login_response = _login(client)
    assert login_response.status_code == 200

    response = client.post("/refresh", json={})
    assert response.status_code == 200
    assert "access_token" in response.get_json()
    assert "refresh_token=" in response.headers.get("Set-Cookie", "")


def test_refresh_preflight_allows_credentials(client):
    response = client.options(
        "/refresh",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )

    assert response.headers["Access-Control-Allow-Origin"] == (
        "http://localhost:3000"
    )
    assert response.headers["Access-Control-Allow-Credentials"] == "true"


def test_multi_tenant_isolation(backend_app):
    redis_client = fakeredis.FakeStrictRedis(decode_responses=True)
    backend_app.redis_velocity_service.redis_client = redis_client
    backend_app.tenant_api_keys = {
        "tenant-key-a": "tenant-a",
        "tenant-key-b": "tenant-b",
    }
    app_client = backend_app.app.test_client()
    payload = {
        "transaction_id": "shared-txn",
        "operation_type": "P2P",
        "sender_id": "sender-a",
        "receiver_id": "receiver-a",
        "agent_id": None,
        "amount": 1000.0,
        "balance_before": 5000.0,
        "sim_age_hours": 100,
        "device_id": "device-a",
        "account_profile": "PARTICULIER",
        "is_new_beneficiary": False,
        "currency": "XOF",
    }

    first = app_client.post(
        "/v2/predict",
        headers={"x-api-key": "tenant-key-a"},
        json=payload,
    )
    second = app_client.post(
        "/v2/predict",
        headers={"x-api-key": "tenant-key-b"},
        json=payload,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    with backend_app.app.app_context():
        rows = backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="shared-txn"
        ).all()
    assert {row.tenant_id for row in rows} == {"tenant-a", "tenant-b"}


def test_history_deletion_routes_are_removed(client, admin_token):
    delete_history = client.delete(
        "/delete-transactions",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    delete_single = client.delete(
        "/admin/transactions/1",
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    assert delete_history.status_code == 404
    assert delete_single.status_code == 404


def test_admin_transactions_are_tenant_scoped(
    backend_app,
    admin_token,
    monkeypatch,
):
    redis_client = fakeredis.FakeStrictRedis(decode_responses=True)
    backend_app.redis_velocity_service.redis_client = redis_client
    monkeypatch.setattr(
        backend_app,
        "tenant_api_keys",
        {"tenant-key-a": "tenant-a", "test-api-key": "default"},
    )
    payload = {
        "transaction_id": "txn-admin-scope-tenant-a",
        "operation_type": "P2P",
        "sender_id": "sender-a",
        "receiver_id": "receiver-a",
        "agent_id": None,
        "amount": 1000.0,
        "balance_before": 5000.0,
        "sim_age_hours": 100,
        "device_id": "device-a",
        "account_profile": "PARTICULIER",
        "is_new_beneficiary": False,
        "currency": "XOF",
    }

    created = backend_app.app.test_client().post(
        "/v2/predict",
        headers={"x-api-key": "tenant-key-a"},
        json=payload,
    )
    assert created.status_code == 200

    listing = backend_app.app.test_client().get(
        "/v2/transactions?per_page=100",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert listing.status_code == 200
    transaction_ids = [
        item["transaction_id"]
        for item in listing.get_json()["transactions"]
    ]
    assert "txn-admin-scope-tenant-a" not in transaction_ids
