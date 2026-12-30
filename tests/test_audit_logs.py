def _admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


def test_audit_logs_filters_pagination_and_actor_email(
    backend_app,
    admin_token,
):
    client = backend_app.app.test_client()
    headers = _admin_headers(admin_token)

    created = client.post(
        "/v2/users",
        headers=headers,
        json={"email": "audit-filter-user@test.local"},
    )
    assert created.status_code == 201

    filtered = client.get(
        "/v2/audit-logs?action=user.created&per_page=100",
        headers=headers,
    )
    assert filtered.status_code == 200
    body = filtered.get_json()
    assert body["logs"]
    assert all(entry["action"] == "user.created" for entry in body["logs"])
    assert all(
        entry["actor_email"] == "admin@test.local"
        for entry in body["logs"]
    )

    api_key = client.post(
        "/v2/api-keys",
        headers=headers,
        json={"label": "audit-key"},
    )
    assert api_key.status_code == 201
    key_logs = client.get(
        "/v2/audit-logs?resource_type=api_key&per_page=100",
        headers=headers,
    )
    assert key_logs.status_code == 200
    assert key_logs.get_json()["logs"]
    assert all(
        entry["resource_type"] == "api_key"
        for entry in key_logs.get_json()["logs"]
    )

    page_one = client.get(
        "/v2/audit-logs?page=1&per_page=1",
        headers=headers,
    )
    assert page_one.status_code == 200
    pagination = page_one.get_json()["pagination"]
    assert pagination["page"] == 1
    assert pagination["per_page"] == 1
    assert pagination["total"] >= 2
    assert pagination["pages"] >= 2
    assert len(page_one.get_json()["logs"]) == 1


def test_audit_logs_rejects_invalid_date_filter(admin_token, backend_app):
    client = backend_app.app.test_client()
    response = client.get(
        "/v2/audit-logs?date_from=not-a-date",
        headers=_admin_headers(admin_token),
    )
    assert response.status_code == 400
    assert response.get_json()["error"] == "date_from invalide"


def test_audit_logs_export_csv_with_filters(backend_app, admin_token):
    client = backend_app.app.test_client()
    headers = _admin_headers(admin_token)

    created = client.post(
        "/v2/users",
        headers=headers,
        json={"email": "audit-export-user@test.local"},
    )
    assert created.status_code == 201

    export = client.get(
        "/v2/audit-logs/export?action=user.created",
        headers=headers,
    )
    assert export.status_code == 200
    assert export.mimetype == "text/csv"
    content = export.get_data(as_text=True)
    assert "created_at,action,actor_id,actor_email" in content
    assert "user.created" in content
    assert "admin@test.local" in content
