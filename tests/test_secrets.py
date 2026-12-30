def test_read_setting_prefers_file(backend_app, tmp_path, monkeypatch):
    secret_file = tmp_path / "jwt_secret"
    secret_file.write_text("file-secret-value\n", encoding="utf-8")
    monkeypatch.setenv("JWT_SECRET_FILE", str(secret_file))

    assert backend_app._read_setting("JWT_SECRET") == "file-secret-value"


def test_read_setting_falls_back_to_environment(
    backend_app,
    monkeypatch,
):
    monkeypatch.delenv("JWT_SECRET_FILE", raising=False)
    monkeypatch.setenv("JWT_SECRET", "env-secret-value")

    assert backend_app._read_setting("JWT_SECRET") == "env-secret-value"
