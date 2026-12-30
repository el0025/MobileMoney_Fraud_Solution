"""Create a tenant and its first administrator securely.

Usage:
    python scripts/provision_tenant.py --slug partner-a \
        --name "Partner A" --admin-email admin@partner-a.example

The password is read with hidden input. For automation only, it can be
provided through the TENANT_ADMIN_PASSWORD environment variable.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

import app as app_module  # noqa: E402
from services.tenant_provisioning import (  # noqa: E402
    ProvisioningError,
    provision_tenant,
)


def read_password():
    password = os.getenv("TENANT_ADMIN_PASSWORD")
    if password:
        return password

    password = getpass.getpass("Mot de passe administrateur : ")
    confirmation = getpass.getpass("Confirmer le mot de passe : ")
    if password != confirmation:
        raise ProvisioningError("Les mots de passe ne correspondent pas.")
    return password


def main():
    parser = argparse.ArgumentParser(
        description="Provisionner un tenant et son premier administrateur."
    )
    parser.add_argument("--slug", required=True)
    parser.add_argument("--name")
    parser.add_argument("--admin-email", required=True)
    args = parser.parse_args()

    try:
        password = read_password()
        with app_module.app.app_context():
            result = provision_tenant(
                db=app_module.db,
                tenant_model=app_module.Tenant,
                user_model=app_module.User,
                audit_model=app_module.AuditLog,
                slug=args.slug,
                name=args.name or args.slug,
                admin_email=args.admin_email,
                admin_password=password,
                password_strength_error=app_module._password_strength_error,
            )
    except ProvisioningError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
