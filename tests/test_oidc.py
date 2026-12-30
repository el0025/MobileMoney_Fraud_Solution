import datetime
import json
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa


ISSUER = "https://idp.test"
CLIENT_ID = "client-1"
CLIENT_SECRET = "secret-1"
FRONTEND_URL = "http://localhost:3000"


def _configure_oidc(monkeypatch):
    monkeypatch.setenv("OIDC_ISSUER", ISSUER)
    monkeypatch.setenv("OIDC_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("OIDC_CLIENT_SECRET", CLIENT_SECRET)
    monkeypatch.setenv(
        "OIDC_REDIRECT_URI",
        "https://localhost/auth/oidc/callback",
    )


def _discovery():
    return {
        "issuer": ISSUER,
        "authorization_endpoint": f"{ISSUER}/authorize",
        "token_endpoint": f"{ISSUER}/token",
        "jwks_uri": f"{ISSUER}/jwks",
        "id_token_signing_alg_values_supported": ["RS256"],
    }


def test_oidc_status_disabled_without_configuration(
    backend_app,
    monkeypatch,
):
    monkeypatch.delenv("OIDC_ISSUER", raising=False)
    monkeypatch.delenv("OIDC_CLIENT_ID", raising=False)
    monkeypatch.delenv("OIDC_CLIENT_SECRET", raising=False)

    response = backend_app.app.test_client().get("/auth/oidc/status")
    assert response.status_code == 200
    assert response.get_json()["enabled"] is False


def test_oidc_login_redirects_to_provider(backend_app, monkeypatch):
    _configure_oidc(monkeypatch)
    monkeypatch.setattr(
        backend_app,
        "_fetch_oidc_discovery",
        lambda issuer: _discovery(),
    )
    client = backend_app.app.test_client()

    status = client.get("/auth/oidc/status")
    assert status.get_json()["enabled"] is True

    response = client.get(
        "/auth/oidc/login",
        follow_redirects=False,
    )
    assert response.status_code == 302
    location = response.headers["Location"]
    assert location.startswith(f"{ISSUER}/authorize?")
    query = parse_qs(urlparse(location).query)
    assert query["response_type"] == ["code"]
    assert query["client_id"] == [CLIENT_ID]
    assert query["redirect_uri"] == [
        "https://localhost/auth/oidc/callback"
    ]
    assert "openid" in query["scope"][0]
    assert query["state"][0]
    assert query["nonce"][0]


def test_oidc_callback_rejects_invalid_state(backend_app, monkeypatch):
    _configure_oidc(monkeypatch)
    monkeypatch.setattr(
        backend_app,
        "_fetch_oidc_discovery",
        lambda issuer: _discovery(),
    )
    client = backend_app.app.test_client()

    response = client.get(
        "/auth/oidc/callback?state=bad&code=abc",
        follow_redirects=False,
    )
    assert response.status_code == 400
    assert response.get_json()["error"] == "state OIDC invalide"


def test_oidc_provisioning_roles_and_domain_restriction(backend_app):
    config = {
        "allowed_domains": {"client.com"},
        "admin_emails": {"admin@client.com"},
        "auto_provision": True,
        "tenant_slug": "tenant-oidc",
    }
    with backend_app.app.app_context():
        admin = backend_app._provision_oidc_user(
            {"email": "admin@client.com"},
            config,
        )
        user = backend_app._provision_oidc_user(
            {"email": "analyst@client.com"},
            config,
        )
        assert admin.role == "admin"
        assert user.role == "user"
        with pytest.raises(PermissionError):
            backend_app._provision_oidc_user(
                {"email": "intruder@evil.com"},
                config,
            )


class _FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def read(self):
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_oidc_callback_full_flow_with_signed_id_token(
    backend_app,
    monkeypatch,
):
    _configure_oidc(monkeypatch)
    monkeypatch.setattr(
        backend_app,
        "_fetch_oidc_discovery",
        lambda issuer: _discovery(),
    )
    client = backend_app.app.test_client()

    login = client.get("/auth/oidc/login", follow_redirects=False)
    query = parse_qs(urlparse(login.headers["Location"]).query)
    state = query["state"][0]
    nonce = query["nonce"][0]

    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    public_jwk = json.loads(
        jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key())
    )
    public_jwk.update({"kid": "test-key", "use": "sig", "alg": "RS256"})
    jwks = {"keys": [public_jwk]}

    now = datetime.datetime.now(datetime.UTC)
    id_token = jwt.encode(
        {
            "iss": ISSUER,
            "aud": CLIENT_ID,
            "sub": "oidc-sub-1",
            "email": "sso-user@test.local",
            "nonce": nonce,
            "iat": now,
            "exp": now + datetime.timedelta(minutes=5),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )

    def fake_urlopen(request_or_url, timeout=10, *args, **kwargs):
        url = (
            request_or_url.full_url
            if hasattr(request_or_url, "full_url")
            else str(request_or_url)
        )
        if url.endswith("/token"):
            return _FakeResponse({"id_token": id_token})
        if url.endswith("/jwks"):
            return _FakeResponse(jwks)
        raise AssertionError(f"Unexpected OIDC URL: {url}")

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    callback = client.get(
        f"/auth/oidc/callback?state={state}&code=code-123",
        follow_redirects=False,
    )
    assert callback.status_code == 302
    assert callback.headers["Location"] == f"{FRONTEND_URL}/login?oidc=1"
    assert "refresh_token=" in callback.headers.get("Set-Cookie", "")

    with backend_app.app.app_context():
        user = backend_app.User.query.filter_by(
            email="sso-user@test.local"
        ).first()
        assert user is not None
        assert user.role == "user"

    refresh = client.post("/refresh", json={})
    assert refresh.status_code == 200
    decoded = jwt.decode(
        refresh.get_json()["access_token"],
        "test-jwt-secret-with-at-least-32-bytes",
        algorithms=["HS256"],
    )
    assert decoded["email"] == "sso-user@test.local"
