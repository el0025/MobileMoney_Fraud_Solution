"""Import partner-provided pilot labels from a controlled CSV file."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
INITIAL_CWD = Path.cwd()
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

import app as app_module  # noqa: E402
from services.pilot_labels import (  # noqa: E402
    LabelImportFormatError,
    import_pilot_labels,
    parse_label_csv,
)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Importer des verdicts CONFIRMED_FRAUD / FALSE_POSITIVE "
            "pour un tenant. Dry-run par défaut."
        )
    )
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--csv", required=True)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Appliquer réellement les verdicts (sinon dry-run).",
    )
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.is_absolute():
        csv_path = INITIAL_CWD / csv_path

    try:
        with csv_path.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as csv_file:
            rows, parse_errors = parse_label_csv(csv_file)
    except (OSError, LabelImportFormatError) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 2

    with app_module.app.app_context():
        tenant = app_module.Tenant.query.filter_by(slug=args.tenant).first()
        if tenant is None:
            print(f"Erreur : tenant '{args.tenant}' introuvable.", file=sys.stderr)
            return 2
        report = import_pilot_labels(
            db=app_module.db,
            evaluation_model=app_module.FraudEvaluationV2,
            audit_model=app_module.AuditLog,
            tenant=tenant,
            rows=rows,
            apply=args.apply,
        )

    report["parse_errors"] = parse_errors
    report["parse_error_count"] = len(parse_errors)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
