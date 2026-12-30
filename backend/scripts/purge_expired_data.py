"""Apply the configured data-retention policy.

Dry-run is the default. Supplying --apply performs the deletion.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

import app as app_module  # noqa: E402
from services.data_retention import (  # noqa: E402
    DEFAULT_RETENTION_DAYS,
    purge_expired_records,
    validate_retention_days,
)


def _configured_days(argument, env_name, default):
    value = argument if argument is not None else os.getenv(env_name, default)
    try:
        return validate_retention_days(int(value))
    except (TypeError, ValueError) as error:
        raise SystemExit(
            f"{env_name} doit être un entier supérieur ou égal à 1."
        ) from error


def main():
    parser = argparse.ArgumentParser(
        description="Purger les données dépassant la politique de rétention."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Effectuer réellement la suppression (dry-run par défaut).",
    )
    parser.add_argument("--evaluation-days", type=int)
    parser.add_argument("--audit-days", type=int)
    parser.add_argument("--revoked-token-days", type=int)
    args = parser.parse_args()

    evaluation_days = _configured_days(
        args.evaluation_days,
        "EVALUATION_RETENTION_DAYS",
        DEFAULT_RETENTION_DAYS["evaluations"],
    )
    audit_days = _configured_days(
        args.audit_days,
        "AUDIT_RETENTION_DAYS",
        DEFAULT_RETENTION_DAYS["audit_logs"],
    )
    revoked_token_days = _configured_days(
        args.revoked_token_days,
        "REVOKED_TOKEN_RETENTION_DAYS",
        DEFAULT_RETENTION_DAYS["revoked_tokens"],
    )

    with app_module.app.app_context():
        report = purge_expired_records(
            db=app_module.db,
            evaluation_model=app_module.FraudEvaluationV2,
            audit_model=app_module.AuditLog,
            revoked_token_model=app_module.RevokedToken,
            evaluation_days=evaluation_days,
            audit_days=audit_days,
            revoked_token_days=revoked_token_days,
            apply=args.apply,
        )

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
