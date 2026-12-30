import bcrypt
import fakeredis


TEST_PASSWORD = "TestPassword123!"
NEW_PASSWORD = "NewStrongPassword!2026"


def _create_tenant_admin(backend_app, tenant_slug, email):
    with backend_app.app.app_context():
        tenant = backend_app.Tenant.query.filter_by(slug=tenant_slug).first()
        if tenant is None:
            tenant = backend_app.Tenant(slug=tenant_slug, name=tenant_slug)
            backend_app.db.session.add(tenant)
            backend_app.db.session.commit()

        user = backend_app.User.query.filter_by(email=email).first()
        if user is None:
            user = backend_app.User(
                tenant_id=tenant.id,
                email=email,
                password_hash=bcrypt.hashpw(
                    TEST_PASSWORD.encode("utf-8"),
                    bcrypt.gensalt(),
                ).decode("utf-8"),
                role="admin",
                is_active=True,
            )
            backend_app.db.session.add(user)
            backend_app.db.session.commit()
        return tenant.id, user.id


def _login(client, email):
    response = client.post(
        "/login",
        json={"email": email, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    return response.get_json()["access_token"]


def _predict_payload(transaction_id):
    return {
        "transaction_id": transaction_id,
        "operation_type": "P2P",
        "sender_id": "sender-b2b",
        "receiver_id": "receiver-b2b",
        "agent_id": None,
        "amount": 1000.0,
        "balance_before": 5000.0,
        "sim_age_hours": 100,
        "device_id": "device-b2b",
        "account_profile": "PARTICULIER",
        "is_new_beneficiary": False,
        "currency": "XOF",
    }


def test_admin_creates_user_with_temporary_password_and_audit(
    backend_app,
    admin_token,
):
    client = backend_app.app.test_client()
    email = "b2b-created-user@test.local"
    response = client.post(
        "/v2/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": email},
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["must_change_password"] is True
    assert body["user"]["role"] == "user"
    assert body["temporary_password"]

    login = client.post(
        "/login",
        json={"email": email, "password": body["temporary_password"]},
    )
    assert login.status_code == 200
    assert login.get_json()["must_change_password"] is True

    logs = client.get(
        "/v2/audit-logs?per_page=100",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert logs.status_code == 200
    actions = [entry["action"] for entry in logs.get_json()["logs"]]
    assert "user.created" in actions


def test_role_change_is_immediate_and_deactivation_revokes_sessions(
    backend_app,
    admin_token,
):
    client = backend_app.app.test_client()
    email = "b2b-role-user@test.local"
    created = client.post(
        "/v2/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": email, "password": TEST_PASSWORD},
    )
    assert created.status_code == 201
    user_id = created.get_json()["user"]["id"]
    user_token = _login(client, email)

    changed = client.post(
        "/v2/auth/change-password",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "current_password": TEST_PASSWORD,
            "new_password": NEW_PASSWORD,
        },
    )
    assert changed.status_code == 200
    user_token = changed.get_json()["access_token"]

    promoted = client.patch(
        f"/v2/users/{user_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"role": "admin"},
    )
    assert promoted.status_code == 200
    assert promoted.get_json()["role"] == "admin"

    users = client.get(
        "/v2/users",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert users.status_code == 200

    deactivated = client.patch(
        f"/v2/users/{user_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert deactivated.status_code == 200
    assert deactivated.get_json()["is_active"] is False

    blocked = client.get(
        "/v2/users",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert blocked.status_code == 401

    login = client.post(
        "/login",
        json={"email": email, "password": NEW_PASSWORD},
    )
    assert login.status_code == 401


def test_admin_reset_password_requires_change_and_revokes_old_session(
    backend_app,
    admin_token,
):
    client = backend_app.app.test_client()
    email = "b2b-reset-user@test.local"
    created = client.post(
        "/v2/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": email, "password": TEST_PASSWORD},
    )
    user_id = created.get_json()["user"]["id"]
    old_token = _login(client, email)

    reset = client.post(
        f"/v2/users/{user_id}/reset-password",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert reset.status_code == 200
    temporary_password = reset.get_json()["temporary_password"]
    assert temporary_password

    old_token_response = client.get(
        "/v2/users",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    assert old_token_response.status_code == 401

    old_login = client.post(
        "/login",
        json={"email": email, "password": TEST_PASSWORD},
    )
    assert old_login.status_code == 401

    temp_login = client.post(
        "/login",
        json={"email": email, "password": temporary_password},
    )
    assert temp_login.status_code == 200
    assert temp_login.get_json()["must_change_password"] is True


def test_admin_cannot_deactivate_self(backend_app, admin_token):
    client = backend_app.app.test_client()
    users = client.get(
        "/v2/users",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    admin = next(
        user for user in users.get_json()
        if user["email"] == "admin@test.local"
    )
    response = client.patch(
        f"/v2/users/{admin['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert response.status_code == 400


def test_tenant_admin_cannot_manage_other_tenant_user(
    backend_app,
    admin_token,
):
    client = backend_app.app.test_client()
    default_user_email = "b2b-tenant-default@test.local"
    created = client.post(
        "/v2/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": default_user_email, "password": TEST_PASSWORD},
    )
    default_user_id = created.get_json()["user"]["id"]

    tenant_id, _ = _create_tenant_admin(
        backend_app,
        "tenant-b2b-admin",
        "admin-tenant-b2b@test.local",
    )
    other_token = _login(client, "admin-tenant-b2b@test.local")

    users = client.get(
        "/v2/users",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert users.status_code == 200
    assert {user["tenant_id"] for user in users.get_json()} == {tenant_id}

    update = client.patch(
        f"/v2/users/{default_user_id}",
        headers={"Authorization": f"Bearer {other_token}"},
        json={"role": "admin"},
    )
    assert update.status_code == 404


def test_api_key_lifecycle_and_tenant_isolation(
    backend_app,
    admin_token,
):
    backend_app.redis_velocity_service.redis_client = (
        fakeredis.FakeStrictRedis(decode_responses=True)
    )
    client = backend_app.app.test_client()
    headers = {"Authorization": f"Bearer {admin_token}"}

    created = client.post(
        "/v2/api-keys",
        headers=headers,
        json={"label": "pilot-default"},
    )
    assert created.status_code == 201
    created_body = created.get_json()
    raw_key = created_body["api_key"]
    key_id = created_body["id"]
    assert raw_key.startswith("sk_")
    assert created_body["key_prefix"] == raw_key[:16]
    assert created_body["scopes"] == ["predict"]
    assert created_body["usage_count"] == 0

    listing = client.get("/v2/api-keys", headers=headers)
    assert listing.status_code == 200
    listed = listing.get_json()
    assert any(item["id"] == key_id for item in listed)
    assert all("api_key" not in item for item in listed)

    predict = client.post(
        "/predict",
        headers={"x-api-key": raw_key},
        json=_predict_payload("txn-b2b-api-key"),
    )
    assert predict.status_code == 200

    refreshed = client.get("/v2/api-keys", headers=headers).get_json()
    stored_key = next(item for item in refreshed if item["id"] == key_id)
    assert stored_key["usage_count"] >= 1
    assert stored_key["last_used_at"] is not None

    _, _ = _create_tenant_admin(
        backend_app,
        "tenant-b2b-key",
        "admin-tenant-b2b-key@test.local",
    )
    other_token = _login(client, "admin-tenant-b2b-key@test.local")
    other_headers = {"Authorization": f"Bearer {other_token}"}

    cross_revoke = client.post(
        f"/v2/api-keys/{key_id}/revoke",
        headers=other_headers,
    )
    assert cross_revoke.status_code == 404

    other_key_response = client.post(
        "/v2/api-keys",
        headers=other_headers,
        json={"label": "pilot-tenant-b"},
    )
    assert other_key_response.status_code == 201
    other_raw_key = other_key_response.get_json()["api_key"]

    other_predict = client.post(
        "/predict",
        headers={"x-api-key": other_raw_key},
        json=_predict_payload("txn-b2b-tenant-key"),
    )
    assert other_predict.status_code == 200
    with backend_app.app.app_context():
        evaluation = backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="txn-b2b-tenant-key"
        ).first()
    assert evaluation.tenant_id == "tenant-b2b-key"

    revoked = client.post(
        f"/v2/api-keys/{key_id}/revoke",
        headers=headers,
    )
    assert revoked.status_code == 200
    assert revoked.get_json()["is_active"] is False

    after_revoke = client.post(
        "/predict",
        headers={"x-api-key": raw_key},
        json=_predict_payload("txn-b2b-revoked-key"),
    )
    assert after_revoke.status_code == 401


def test_api_key_expiry_and_scope_enforcement(
    backend_app,
    admin_token,
):
    backend_app.redis_velocity_service.redis_client = (
        fakeredis.FakeStrictRedis(decode_responses=True)
    )
    client = backend_app.app.test_client()
    headers = {"Authorization": f"Bearer {admin_token}"}

    invalid_scopes = client.post(
        "/v2/api-keys",
        headers=headers,
        json={"label": "bad-scope", "scopes": ["admin"]},
    )
    assert invalid_scopes.status_code == 400

    invalid_expiry = client.post(
        "/v2/api-keys",
        headers=headers,
        json={"label": "bad-expiry", "expires_in_days": 0},
    )
    assert invalid_expiry.status_code == 400

    created = client.post(
        "/v2/api-keys",
        headers=headers,
        json={
            "label": "expiring-key",
            "scopes": ["predict"],
            "expires_in_days": 30,
        },
    )
    assert created.status_code == 201
    created_body = created.get_json()
    raw_key = created_body["api_key"]
    key_id = created_body["id"]
    assert created_body["expires_at"] is not None

    with backend_app.app.app_context():
        api_key = backend_app.db.session.get(backend_app.ApiKey, key_id)
        api_key.expires_at = backend_app._utcnow_naive() - (
            backend_app.datetime.timedelta(days=1)
        )
        backend_app.db.session.commit()
    backend_app._api_key_tenant_cache.clear()

    expired = client.post(
        "/predict",
        headers={"x-api-key": raw_key},
        json=_predict_payload("txn-b2b-expired-key"),
    )
    assert expired.status_code == 401
    assert expired.get_json()["error"] == "API key expirée"

    no_scope_key = "sk_no_scope_" + "x" * 24
    with backend_app.app.app_context():
        tenant = backend_app.ensure_default_tenant()
        backend_app.db.session.add(
            backend_app.ApiKey(
                tenant_id=tenant.id,
                key_prefix=no_scope_key[:16],
                key_hash=backend_app._hash_api_key(no_scope_key),
                label="no-scope",
                scopes=[],
                is_active=True,
                usage_count=0,
            )
        )
        backend_app.db.session.commit()
    backend_app._api_key_tenant_cache.clear()

    denied = client.post(
        "/predict",
        headers={"x-api-key": no_scope_key},
        json=_predict_payload("txn-b2b-no-scope"),
    )
    assert denied.status_code == 403
    assert denied.get_json()["error"] == "Scope API insuffisant"
