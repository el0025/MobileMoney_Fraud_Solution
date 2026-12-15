import importlib.util
import os
import sqlite3
import sys
from pathlib import Path

import bcrypt
import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"

TEST_PASSWORD = "TestPassword123!"
ADMIN_EMAIL = "admin@test.local"
USER_EMAIL = "user@test.local"


def _create_users_database(database_path):
    connection = sqlite3.connect(database_path)
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE token_blacklist (
            token TEXT PRIMARY KEY,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    password_hash = bcrypt.hashpw(
        TEST_PASSWORD.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")

    cursor.executemany(
        "INSERT INTO users (email, password, role) VALUES (?, ?, ?)",
        [
            (ADMIN_EMAIL, password_hash, "admin"),
            (USER_EMAIL, password_hash, "user"),
        ],
    )
    connection.commit()
    connection.close()


@pytest.fixture(scope="session")
def backend_app(tmp_path_factory):
    runtime_dir = tmp_path_factory.mktemp("backend-runtime")
    users_database = runtime_dir / "users.db"
    transactions_database = runtime_dir / "transactions.db"
    _create_users_database(users_database)

    original_cwd = Path.cwd()
    environment_names = (
        "API_KEY",
        "COOKIE_SECURE",
        "DATABASE_URL",
        "FRONTEND_URL",
        "JWT_SECRET",
        "PYTHONIOENCODING",
        "USERS_DB_PATH",
        "TRANSACTIONS_DB_PATH",
    )
    original_environment = {
        name: os.environ.get(name) for name in environment_names
    }

    os.environ.update(
        {
            "API_KEY": "test-api-key",
            "COOKIE_SECURE": "false",
            "DATABASE_URL": f"sqlite:///{transactions_database.as_posix()}",
            "FRONTEND_URL": "http://localhost:3000",
            "JWT_SECRET": "test-jwt-secret-with-at-least-32-bytes",
            "PYTHONIOENCODING": "utf-8",
            "USERS_DB_PATH": str(users_database),
            "TRANSACTIONS_DB_PATH": str(transactions_database),
        }
    )

    backend_path = str(BACKEND_DIR)
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)

    os.chdir(runtime_dir)
    try:
        spec = importlib.util.spec_from_file_location(
            "fraud_backend_app", BACKEND_DIR / "app.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        module.app.config.update(TESTING=True)
        module.limiter.enabled = False
        with module.app.app_context():
            module.db.create_all()
            tenant = module.ensure_default_tenant()
            for email, role in (
                (ADMIN_EMAIL, "admin"),
                (USER_EMAIL, "user"),
            ):
                password_hash = bcrypt.hashpw(
                    TEST_PASSWORD.encode("utf-8"),
                    bcrypt.gensalt(),
                ).decode("utf-8")
                module.db.session.add(
                    module.User(
                        tenant_id=tenant.id,
                        email=email,
                        password_hash=password_hash,
                        role=role,
                    )
                )
            module.db.session.commit()
        yield module
    finally:
        os.chdir(original_cwd)
        for name, value in original_environment.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


@pytest.fixture()
def client(backend_app):
    return backend_app.app.test_client()


@pytest.fixture()
def admin_token(client):
    response = client.post(
        "/login",
        json={"email": ADMIN_EMAIL, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    return response.get_json()["access_token"]


@pytest.fixture()
def user_token(client):
    response = client.post(
        "/login",
        json={"email": USER_EMAIL, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    return response.get_json()["access_token"]
