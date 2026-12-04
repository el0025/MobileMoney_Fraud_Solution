def test_utilisateur_standard_ne_peut_pas_lister_toutes_les_transactions(
    client,
    user_token,
):
    response = client.get(
        "/transactions",
        headers={"Authorization": f"Bearer {user_token}"},
    )

    assert response.status_code == 403
    assert response.get_json()["error"] == "Accès refusé"
