import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_script(name):
    path = PROJECT_ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_backup_helpers_checksum_and_database_url():
    backup_script = _load_script("backup_postgres")
    sample = PROJECT_ROOT / "pytest.ini"
    expected_length = len(
        __import__("hashlib").sha256(sample.read_bytes()).hexdigest()
    )
    assert len(backup_script.sha256_file(sample)) == expected_length

    environment, database = backup_script.database_env_from_url(
        "postgresql+psycopg2://user:p%40ss@db.local:5433/fraud_detection"
    )
    assert environment["PGHOST"] == "db.local"
    assert environment["PGPORT"] == "5433"
    assert environment["PGUSER"] == "user"
    assert environment["PGPASSWORD"] == "p@ss"
    assert database == "fraud_detection"


def test_restore_checksum_rejects_modified_backup(tmp_path):
    backup_script = _load_script("backup_postgres")
    restore_script = _load_script("restore_postgres")
    backup_path = tmp_path / "sample.dump"
    backup_path.write_bytes(b"valid-backup")
    checksum = backup_script.sha256_file(backup_path)
    backup_path.with_suffix(".dump.sha256").write_text(
        f"{checksum}  sample.dump\n",
        encoding="utf-8",
    )

    assert restore_script.verify_checksum(backup_path) == checksum

    backup_path.write_bytes(b"modified-backup")
    with pytest.raises(ValueError, match="SHA-256"):
        restore_script.verify_checksum(backup_path)


def test_operational_scripts_expose_help():
    for relative_path in (
        "scripts/backup_postgres.py",
        "scripts/restore_postgres.py",
    ):
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / relative_path), "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
