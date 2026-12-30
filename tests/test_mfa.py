import jwt

from conftest import TEST_PASSWORD, USER_EMAIL


JWT_SECRET = "test-jwt-secret-with-at-least-32-bytes"


def test_totp_generation_and_verification(backend_app):
    secret = backend_app._generate_totp_secret()
    code = backend_app._totp_code(secret)

    assert len(code) == 6
    assert backend_app._verify_totp(secret, code) is True
    wrong = "000000" if code != "000000" else "111111"
    assert backend_app._verify_totp(secret, wrong) is False


def test_mfa_setup_login_and_disable(backend_app):
    client = backend_app.app.test_client()

    try:
        initial_login = client.post(
            "/login",
            json={"email": USER_EMAIL, "password": TEST_PASSWORD},
        )
        assert initial_login.status_code == 200
        token = initial_login.get_json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        status = client.get("/v2/auth/mfa/status", headers=headers)
        assert status.status_code == 200
        assert status.get_json()["mfa_enabled"] is False

        setup = client.post("/v2/auth/mfa/setup", headers=headers)
        assert setup.status_code == 200
        secret = setup.get_json()["secret"]
        assert setup.get_json()["otpauth_uri"].startswith("otpauth://totp/")

        code = backend_app._totp_code(secret)
        enabled = client.post(
            "/v2/auth/mfa/enable",
            headers=headers,
            json={"code": code},
        )
        assert enabled.status_code == 200
        assert enabled.get_json()["mfa_enabled"] is True

        login = client.post(
            "/login",
            json={"email": USER_EMAIL, "password": TEST_PASSWORD},
        )
        assert login.status_code == 200
        login_body = login.get_json()
        assert login_body["mfa_required"] is True
        assert "access_token" not in login_body
        mfa_token = login_body["mfa_token"]

        wrong_code = "000000" if code != "000000" else "111111"
        rejected = client.post(
            "/login/mfa",
            json={"mfa_token": mfa_token, "code": wrong_code},
        )
        assert rejected.status_code == 401
        assert rejected.get_json()["error"] == "Code MFA invalide"

        verified = client.post(
            "/login/mfa",
            json={"mfa_token": mfa_token, "code": code},
        )
        assert verified.status_code == 200
        verified_body = verified.get_json()
        access_token = verified_body["access_token"]
        decoded = jwt.decode(
            access_token,
            JWT_SECRET,
            algorithms=["HS256"],
        )
        assert decoded["type"] == "access"
        assert decoded["email"] == USER_EMAIL

        replay = client.post(
            "/login/mfa",
            json={"mfa_token": mfa_token, "code": code},
        )
        assert replay.status_code == 401

        mfa_token_on_api = client.get(
            "/v2/auth/mfa/status",
            headers={"Authorization": f"Bearer {mfa_token}"},
        )
        assert mfa_token_on_api.status_code == 401

        disable_code = backend_app._totp_code(secret)
        disabled = client.post(
            "/v2/auth/mfa/disable",
            headers={"Authorization": f"Bearer {access_token}"},
            json={
                "current_password": TEST_PASSWORD,
                "code": disable_code,
            },
        )
        assert disabled.status_code == 200
        assert disabled.get_json()["mfa_enabled"] is False

        login_without_mfa = client.post(
            "/login",
            json={"email": USER_EMAIL, "password": TEST_PASSWORD},
        )
        assert login_without_mfa.status_code == 200
        assert "access_token" in login_without_mfa.get_json()
    finally:
        with backend_app.app.app_context():
            user = backend_app.User.query.filter_by(email=USER_EMAIL).first()
            if user is not None:
                user.mfa_enabled = False
                user.mfa_secret = None
                backend_app.db.session.commit()
