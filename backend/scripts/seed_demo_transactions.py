"""Seed deterministic demo transactions into an isolated demo tenant."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

import app as app_module  # noqa: E402
from services.demo_data import (  # noqa: E402
    MARKET_CONFIGS,
    seed_demo_transactions,
    validate_demo_identity,
)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Générer des transactions de démonstration via le vrai moteur v2."
        )
    )
    parser.add_argument(
        "--tenant",
        required=True,
        help="Slug du tenant de démonstration, commençant par demo.",
    )
    parser.add_argument(
        "--run-id",
        default=datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ"),
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Supprimer uniquement les évaluations et compteurs Redis du tenant demo.",
    )
    parser.add_argument(
        "--market",
        choices=sorted(MARKET_CONFIGS),
        default="cd",
        help=(
            "Pack de démonstration : cd (CDF, défaut), xof, xaf, "
            "ghs, ngn, kes ou usd."
        ),
    )
    args = parser.parse_args()

    try:
        validate_demo_identity(args.tenant, args.run_id)
        with app_module.app.app_context():
            tenant = app_module.Tenant.query.filter_by(
                slug=args.tenant
            ).first()
            if tenant is None:
                raise ValueError(
                    "Tenant introuvable. Exécutez d'abord provision_tenant.py "
                    f"avec --slug {args.tenant}."
                )
            results = seed_demo_transactions(
                predict_service=app_module.predict_v2_service,
                db=app_module.db,
                evaluation_model=app_module.FraudEvaluationV2,
                tenant_slug=args.tenant,
                run_id=args.run_id,
                redis_client=app_module.redis_velocity_service.redis_client,
                reset=args.reset,
                market=args.market,
            )
    except Exception as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1

    decisions = {}
    for result in results:
        decisions[result["decision"]] = decisions.get(result["decision"], 0) + 1
    print(
        json.dumps(
            {
                "tenant": args.tenant,
                "run_id": args.run_id,
                "market": args.market,
                "currency": MARKET_CONFIGS[args.market]["currency"],
                "transactions": results,
                "decision_counts": decisions,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
