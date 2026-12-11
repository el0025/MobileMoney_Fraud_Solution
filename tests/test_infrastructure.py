def test_health_ok_when_database_and_redis_are_up(backend_app):
    response = backend_app.app.test_client().get("/system/health")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "OK"
    assert payload["components"]["database"] == "UP"
    assert payload["components"]["redis"] == "UP"


def test_health_returns_503_when_redis_is_down(backend_app, monkeypatch):
    monkeypatch.setattr(
        backend_app.redis_velocity_service.redis_client,
        "ping",
        lambda: (_ for _ in ()).throw(RuntimeError("redis down")),
    )

    response = backend_app.app.test_client().get("/system/health")

    assert response.status_code == 503
    payload = response.get_json()
    assert payload["status"] == "DEGRADED"
    assert payload["components"]["redis"] == "DOWN"
