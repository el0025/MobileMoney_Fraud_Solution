"""Create a verified PostgreSQL custom-format backup.

The default docker mode runs pg_dump inside the Compose database service.
The native mode requires pg_dump in PATH and a PostgreSQL DATABASE_URL.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlparse


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as backup_file:
        for chunk in iter(lambda: backup_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def database_env_from_url(database_url):
    normalized = str(database_url or "").replace(
        "postgresql+psycopg2://",
        "postgresql://",
        1,
    )
    parsed = urlparse(normalized)
    if parsed.scheme not in {"postgresql", "postgres"} or not parsed.hostname:
        raise ValueError("DATABASE_URL PostgreSQL invalide.")
    database = unquote(parsed.path.lstrip("/"))
    if not DB_NAME_PATTERN.fullmatch(database):
        raise ValueError("Nom de base PostgreSQL invalide.")

    environment = os.environ.copy()
    environment.update(
        {
            "PGHOST": parsed.hostname,
            "PGPORT": str(parsed.port or 5432),
            "PGUSER": unquote(parsed.username or ""),
            "PGPASSWORD": unquote(parsed.password or ""),
            "PGDATABASE": database,
        }
    )
    return environment, database


def _prune_old_backups(output_dir, prefix, retention_days):
    if retention_days <= 0:
        return []
    cutoff = time.time() - retention_days * 86400
    removed = []
    for backup_path in output_dir.glob(f"{prefix}_*.dump"):
        if backup_path.stat().st_mtime >= cutoff:
            continue
        checksum_path = backup_path.with_suffix(".dump.sha256")
        backup_path.unlink()
        if checksum_path.exists():
            checksum_path.unlink()
        removed.append(str(backup_path))
    return sorted(removed)


def run_backup(args):
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")
    backup_path = output_dir / f"{args.prefix}_{timestamp}.dump"
    partial_path = backup_path.with_suffix(".dump.part")
    checksum_path = backup_path.with_suffix(".dump.sha256")

    if args.mode == "docker":
        compose_file = Path(args.compose_file).resolve()
        command = [
            "docker",
            "compose",
            "-f",
            str(compose_file),
        ]
        if args.compose_env_file:
            command.extend(
                [
                    "--env-file",
                    str(Path(args.compose_env_file).resolve()),
                ]
            )
        command.extend(
            [
            "exec",
            "-T",
            args.service,
            "sh",
            "-c",
            (
                'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" '
                "--format=custom --no-owner --no-privileges"
            ),
            ]
        )
        command_env = os.environ.copy()
    else:
        database_url = args.database_url or os.getenv("DATABASE_URL")
        command_env, _ = database_env_from_url(database_url)
        pg_dump = args.pg_dump or shutil.which("pg_dump")
        if not pg_dump:
            raise RuntimeError("pg_dump introuvable dans PATH.")
        command = [
            pg_dump,
            "--format=custom",
            "--no-owner",
            "--no-privileges",
        ]

    try:
        with partial_path.open("wb") as output_file:
            result = subprocess.run(
                command,
                cwd=PROJECT_ROOT,
                env=command_env,
                stdout=output_file,
                stderr=subprocess.PIPE,
                check=False,
            )
        if result.returncode != 0:
            raise RuntimeError(
                "Échec de pg_dump : "
                + result.stderr.decode("utf-8", errors="replace").strip()
            )
        partial_path.replace(backup_path)
    except Exception:
        partial_path.unlink(missing_ok=True)
        raise

    checksum = sha256_file(backup_path)
    checksum_path.write_text(
        f"{checksum}  {backup_path.name}\n",
        encoding="utf-8",
    )
    removed = _prune_old_backups(
        output_dir,
        args.prefix,
        args.retention_days,
    )
    return {
        "backup": str(backup_path),
        "checksum_file": str(checksum_path),
        "sha256": checksum,
        "size_bytes": backup_path.stat().st_size,
        "pruned_files": removed,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Créer une sauvegarde PostgreSQL vérifiée."
    )
    parser.add_argument(
        "--mode",
        choices=["docker", "native"],
        default="docker",
    )
    parser.add_argument(
        "--output-dir",
        default=str(PROJECT_ROOT / "backups" / "postgres"),
    )
    parser.add_argument("--prefix", default="fraud_detection")
    parser.add_argument("--retention-days", type=int, default=30)
    parser.add_argument(
        "--compose-file",
        default=str(PROJECT_ROOT / "docker-compose.yml"),
    )
    parser.add_argument("--compose-env-file")
    parser.add_argument("--service", default="db")
    parser.add_argument("--database-url")
    parser.add_argument("--pg-dump")
    args = parser.parse_args()

    if args.retention_days < 0:
        parser.error("--retention-days doit être supérieur ou égal à 0.")

    try:
        report = run_backup(args)
    except Exception as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
