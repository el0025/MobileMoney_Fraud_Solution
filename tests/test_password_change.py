import bcrypt
import jwt


JWT_SECRET = "test-jwt-secret-with-at-least-32-bytes"
TEMP_PASSWORD = "TempPassword123!"
NEW_PASSWORD = "NewStrongPassword!2026"


def _create_temp_user(backend_app, email):
    with backend_app.app.app_context():
        tenant = backend_app.ensure_default_tenant()
        password_hash = bcrypt.hashpw(
            TEMP_PASSWORD.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8")
        user = backend_app.User(
            tenant_id=tenant.id,
            email=email,
            password_hash=password_hash,
            role="user",
            must_change_password=True,
        )
        backend_app.db.session.add(user)
        backend_app.db.session.commit()
        return user.id


def test_must_change_password_flow(backend_app):
    client = backend_app.app.test_client()
    email = "pwd-change@test.local"
    _create_temp_user(backend_app, email)

    login = client.post(
        "/login",
        json={"email": email, "password": TEMP_PASSWORD},
    )
    assert login.status_code == 200
    payload = login.get_json()
    assert payload["must_change_password"] is True
    token = payload["access_token"]

    decoded = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    assert decoded["must_change_password"] is True

    blocked = client.get(
        "/v2/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert blocked.status_code == 403
    assert blocked.get_json()["error"] == "Changement de mot de passe requis"

    weak = client.post(
        "/v2/auth/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "current_password": TEMP_PASSWORD,
            "new_password": "weak",
        },
    )
    assert weak.status_code == 400

    changed = client.post(
        "/v2/auth/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "current_password": TEMP_PASSWORD,
            "new_password": NEW_PASSWORD,
        },
    )
    assert changed.status_code == 200
    change_payload = changed.get_json()
    assert change_payload["must_change_password"] is False
    new_decoded = jwt.decode(
        change_payload["access_token"],
        JWT_SECRET,
        algorithms=["HS256"],
    )
    assert new_decoded["must_change_password"] is False

    old_login = client.post(
        "/login",
        json={"email": email, "password": TEMP_PASSWORD},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/login",
        json={"email": email, "password": NEW_PASSWORD},
    )
    assert new_login.status_code == 200
    assert new_login.get_json()["must_change_password"] is False


def test_admin_register_forces_password_change(backend_app, admin_token):
    client = backend_app.app.test_client()
    email = "new-user@test.local"

    created = client.post(
        "/register",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": email},
    )
    assert created.status_code == 201
    body = created.get_json()
    assert body["must_change_password"] is True
    temporary_password = body["temporary_password"]
    assert temporary_password

    login = client.post(
        "/login",
        json={"email": email, "password": temporary_password},
    )
    assert login.status_code == 200
    assert login.get_json()["must_change_password"] is True
    token = login.get_json()["access_token"]

    blocked = client.get(
        "/v2/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert blocked.status_code == 403

    changed = client.post(
        "/v2/auth/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "current_password": temporary_password,
            "new_password": NEW_PASSWORD,
        },
    )
    assert changed.status_code == 200


def test_admin_register_rejects_weak_password(backend_app, admin_token):
    client = backend_app.app.test_client()
    response = client.post(
        "/register",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"email": "weak-user@test.local", "password": "weak"},
    )
    assert response.status_code == 400
