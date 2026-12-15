from pathlib import Path

from alembic import command
from alembic.config import Config


def test_alembic_migrations_apply_and_downgrade(tmp_path, monkeypatch):
    backend_dir = Path(__file__).resolve().parents[1] / "backend"
    database_path = tmp_path / "migration.db"

    monkeypatch.setenv(
        "DATABASE_URL",
        f"sqlite:///{database_path.as_posix()}",
    )
    monkeypatch.setenv("ALEMBIC_CONTEXT", "1")

    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option(
        "script_location",
        str(backend_dir / "migrations"),
    )

    command.upgrade(config, "head")
    command.downgrade(config, "base")

    assert database_path.exists()
