import datetime
import os
import uuid

import bcrypt
import jwt


def _make_access_token(role, email):
    return jwt.encode(
        {
            "type": "access",
            "email": email,
            "role": role,
            "jti": str(uuid.uuid4()),
            "exp": datetime.datetime.now(datetime.UTC)
            + datetime.timedelta(minutes=15),
        },
        os.environ["JWT_SECRET"],
        algorithm="HS256",
    )


def _valid_v2_payload():
    return {
        "transaction_id": "txn-lot0-characterization",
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


def _create_user(backend_app, email, role):
    with backend_app.app.app_context():
        tenant = backend_app.ensure_default_tenant()
        user = backend_app.User.query.filter_by(email=email).first()
        if user is None:
            user = backend_app.User(
                tenant_id=tenant.id,
                email=email,
                password_hash=bcrypt.hashpw(
                    b"TestPassword123!",
                    bcrypt.gensalt(),
                ).decode("utf-8"),
                role=role,
            )
            backend_app.db.session.add(user)
            backend_app.db.session.commit()
        return user


def test_logout_revokes_access_token_and_clears_refresh_cookie(
    backend_app,
    client,
):
    _create_user(backend_app, "lot0-logout@test.local", "admin")
    access_token = _make_access_token("admin", "lot0-logout@test.local")
    headers = {"Authorization": f"Bearer {access_token}"}

    before_logout = client.get("/v2/users", headers=headers)
    assert before_logout.status_code == 200

    logout_response = client.post("/logout", headers=headers)
    assert logout_response.status_code == 200

    set_cookie = logout_response.headers.get("Set-Cookie", "")
    assert "refresh_token=;" in set_cookie
    assert "Expires=Thu, 01 Jan 1970" in set_cookie

    after_logout = client.get("/v2/users", headers=headers)
    assert after_logout.status_code == 401


def test_review_queue_requires_admin_role(backend_app, client):
    _create_user(backend_app, "lot0-admin@test.local", "admin")
    _create_user(backend_app, "lot0-user@test.local", "user")
    admin_token = _make_access_token("admin", "lot0-admin@test.local")
    user_token = _make_access_token("user", "lot0-user@test.local")

    user_response = client.get(
        "/v2/transactions/review-queue",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert user_response.status_code == 403

    admin_response = client.get(
        "/v2/transactions/review-queue",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_response.status_code == 200
    assert isinstance(admin_response.get_json(), list)


def test_v2_predict_requires_api_key(backend_app):
    response = backend_app.app.test_client().post(
        "/v2/predict",
        json=_valid_v2_payload(),
    )

    assert response.status_code == 401
    assert response.get_json()["error"] == "API key manquante"
