"""Verify and restore a PostgreSQL backup into a safe target database."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_]+$")


def verify_checksum(backup_path, checksum_path=None):
    backup_path = Path(backup_path).resolve()
    checksum_file = (
        Path(checksum_path).resolve()
        if checksum_path
        else backup_path.with_suffix(".dump.sha256")
    )
    if not backup_path.exists():
        raise FileNotFoundError(f"Sauvegarde introuvable : {backup_path}")
    if not checksum_file.exists():
        raise FileNotFoundError(
            f"Empreinte SHA-256 introuvable : {checksum_file}"
        )

    expected = checksum_file.read_text(encoding="utf-8").strip().split()[0]
    actual = sha256_file(backup_path)
    if actual != expected:
        raise ValueError(
            f"Empreinte SHA-256 incorrecte pour {backup_path.name}."
        )
    return actual


def sha256_file(path):
    import hashlib

    digest = hashlib.sha256()
    with Path(path).open("rb") as backup_file:
        for chunk in iter(lambda: backup_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run_checked(command, *, cwd, input_path=None, env=None):
    stdin_file = Path(input_path).open("rb") if input_path else None
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            stdin=stdin_file,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    finally:
        if stdin_file:
            stdin_file.close()
    if result.returncode != 0:
        raise RuntimeError(
            result.stderr.decode("utf-8", errors="replace").strip()
            or "Commande PostgreSQL en échec."
        )
    return result.stdout.decode("utf-8", errors="replace")


def _docker_command(compose_file, service, *arguments, compose_env_file=None):
    command = [
        "docker",
        "compose",
        "-f",
        str(Path(compose_file).resolve()),
    ]
    if compose_env_file:
        command.extend(
            [
                "--env-file",
                str(Path(compose_env_file).resolve()),
            ]
        )
    command.extend(["exec", "-T", service, *arguments])
    return command


def _target_exists_docker(args):
    output = _run_checked(
        _docker_command(
            args.compose_file,
            args.service,
            "sh",
            "-c",
            (
                'psql -U "$POSTGRES_USER" -d postgres -tAc '
                f'"SELECT 1 FROM pg_database WHERE datname=\'{args.target_db}\'"'
            ),
            compose_env_file=args.compose_env_file,
        ),
        cwd=PROJECT_ROOT,
    )
    return output.strip() == "1"


def _source_db_docker(args):
    return _run_checked(
        _docker_command(
            args.compose_file,
            args.service,
            "printenv",
            "POSTGRES_DB",
            compose_env_file=args.compose_env_file,
        ),
        cwd=PROJECT_ROOT,
    ).strip()


def _restore_docker(args, backup_path):
    if not _target_exists_docker(args):
        command = _docker_command(
            args.compose_file,
            args.service,
            "sh",
            "-c",
            (
                'createdb -U "$POSTGRES_USER" '
                f"'{args.target_db}'"
            ),
            compose_env_file=args.compose_env_file,
        )
        _run_checked(command, cwd=PROJECT_ROOT)

    _run_checked(
        _docker_command(
            args.compose_file,
            args.service,
            "sh",
            "-c",
            (
                'pg_restore -U "$POSTGRES_USER" --clean --if-exists '
                "--no-owner --no-privileges "
                f"--dbname '{args.target_db}'"
            ),
            compose_env_file=args.compose_env_file,
        ),
        cwd=PROJECT_ROOT,
        input_path=backup_path,
    )


def _native_env_and_db(args):
    from importlib.util import module_from_spec, spec_from_file_location

    module_path = PROJECT_ROOT / "scripts" / "backup_postgres.py"
    spec = spec_from_file_location("backup_postgres_helpers", module_path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.database_env_from_url(args.database_url or os.getenv("DATABASE_URL"))


def _restore_native(args, backup_path):
    environment, source_db = _native_env_and_db(args)
    if args.target_db == source_db and not args.allow_overwrite:
        raise PermissionError(
            "La restauration vers la base source exige --allow-overwrite."
        )
    pg_restore = args.pg_restore or shutil.which("pg_restore")
    createdb = args.createdb or shutil.which("createdb")
    psql = args.psql or shutil.which("psql")
    if not pg_restore or not createdb or not psql:
        raise RuntimeError(
            "pg_restore, createdb ou psql introuvable dans PATH."
        )

    probe = subprocess.run(
        [psql, "-d", "postgres", "-tAc",
         f"SELECT 1 FROM pg_database WHERE datname='{args.target_db}'"],
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if probe.returncode != 0:
        raise RuntimeError(
            probe.stderr.decode("utf-8", errors="replace").strip()
            or "Vérification de la base cible impossible."
        )
    if probe.stdout.decode().strip() != "1":
        create_env = dict(environment)
        create_env["PGDATABASE"] = "postgres"
        _run_checked(
            [createdb, args.target_db],
            cwd=PROJECT_ROOT,
            env=create_env,
        )

    target_env = dict(environment)
    target_env["PGDATABASE"] = args.target_db
    _run_checked(
        [
            pg_restore,
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
        ],
        cwd=PROJECT_ROOT,
        input_path=backup_path,
        env=target_env,
    )


def main():
    parser = argparse.ArgumentParser(
        description="Vérifier et restaurer une sauvegarde PostgreSQL."
    )
    parser.add_argument("--backup", required=True)
    parser.add_argument("--checksum")
    parser.add_argument("--target-db")
    parser.add_argument("--mode", choices=["docker", "native"], default="docker")
    parser.add_argument(
        "--compose-file",
        default=str(PROJECT_ROOT / "docker-compose.yml"),
    )
    parser.add_argument("--compose-env-file")
    parser.add_argument("--service", default="db")
    parser.add_argument("--database-url")
    parser.add_argument("--pg-restore")
    parser.add_argument("--createdb")
    parser.add_argument("--psql")
    parser.add_argument("--allow-overwrite", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    if not args.verify_only and not args.target_db:
        parser.error("--target-db est requis pour une restauration.")
    if args.target_db and not DB_NAME_PATTERN.fullmatch(args.target_db):
        parser.error(
            "--target-db doit contenir uniquement lettres, chiffres et _."
        )

    backup_path = Path(args.backup).resolve()
    try:
        checksum = verify_checksum(backup_path, args.checksum)
        if args.verify_only:
            if args.mode == "docker":
                _run_checked(
                    _docker_command(
                        args.compose_file,
                        args.service,
                        "pg_restore",
                        "--list",
                        compose_env_file=args.compose_env_file,
                    ),
                    cwd=PROJECT_ROOT,
                    input_path=backup_path,
                )
            else:
                pg_restore = args.pg_restore or shutil.which("pg_restore")
                if not pg_restore:
                    raise RuntimeError("pg_restore introuvable dans PATH.")
                _run_checked(
                    [pg_restore, "--list"],
                    cwd=PROJECT_ROOT,
                    input_path=backup_path,
                )
            report = {
                "backup": str(backup_path),
                "sha256": checksum,
                "verified": True,
            }
        else:
            if args.mode == "docker":
                source_db = _source_db_docker(args)
                if source_db == args.target_db and not args.allow_overwrite:
                    raise PermissionError(
                        "Restauration sur la base source refusée sans "
                        "--allow-overwrite."
                    )
                _restore_docker(args, backup_path)
            else:
                _restore_native(args, backup_path)
            report = {
                "backup": str(backup_path),
                "sha256": checksum,
                "verified": True,
                "restored_to": args.target_db,
            }
    except Exception as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
