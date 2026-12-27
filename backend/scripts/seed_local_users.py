"""Create or reset local admin and user accounts.

Usage (from backend/):
    python scripts/seed_local_users.py [admin_password] [user_password]

If no password is provided, strong random passwords are generated and printed.
"""

import argparse
import os
import secrets
import sys
from pathlib import Path

import bcrypt


BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

import app as app_module  # noqa: E402


ADMIN_EMAIL = "admin@fraudvision.local"
USER_EMAIL = "user@fraudvision.local"


def resolve_passwords(args):
    if args.admin_password and args.user_password:
        return args.admin_password, args.user_password
    if args.admin_password:
        return args.admin_password, args.admin_password
    return secrets.token_urlsafe(18), secrets.token_urlsafe(18)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("admin_password", nargs="?")
    parser.add_argument("user_password", nargs="?")
    args = parser.parse_args()

    admin_password, user_password = resolve_passwords(args)
    accounts = (
        (ADMIN_EMAIL, "admin", admin_password),
        (USER_EMAIL, "user", user_password),
    )

    with app_module.app.app_context():
        app_module.db.create_all()
        tenant = app_module.ensure_default_tenant()

        for email, role, password in accounts:
            password_hash = bcrypt.hashpw(
                password.encode("utf-8"),
                bcrypt.gensalt(),
            ).decode("utf-8")

            user = app_module.User.query.filter_by(email=email).first()
            if user is None:
                user = app_module.User(
                    tenant_id=tenant.id,
                    email=email,
                    password_hash=password_hash,
                    role=role,
                )
                app_module.db.session.add(user)
            else:
                user.tenant_id = tenant.id
                user.password_hash = password_hash
                user.role = role
                user.is_active = True

        app_module.db.session.commit()

    print("Comptes locaux prêts :")
    print(f"  admin : {ADMIN_EMAIL} / {admin_password}")
    print(f"  user  : {USER_EMAIL} / {user_password}")


if __name__ == "__main__":
    main()
