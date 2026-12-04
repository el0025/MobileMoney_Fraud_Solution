from conftest import ADMIN_EMAIL, TEST_PASSWORD


def test_login_valide_retourne_un_access_token(client):
    response = client.post(
        "/login",
        json={"email": ADMIN_EMAIL, "password": TEST_PASSWORD},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["message"] == "Login réussi"
    assert payload["access_token"]
    assert payload["refresh_token"]


def test_login_invalide_est_refuse(client):
    response = client.post(
        "/login",
        json={"email": ADMIN_EMAIL, "password": "mot-de-passe-incorrect"},
    )

    assert response.status_code == 401
    assert response.get_json()["error"] == "Email ou mot de passe incorrect"


def test_route_admin_sans_token_est_refusee(client):
    response = client.get("/users")

    assert response.status_code == 401
    assert response.get_json()["error"] == "Token manquant"


def test_route_admin_avec_token_admin_est_autorisee(client, admin_token):
    response = client.get(
        "/users",
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    assert response.status_code == 200
    assert isinstance(response.get_json(), list)
