"""Create or reset local admin and user accounts securely.

Usage (from backend/):
    python scripts/seed_local_users.py [--temporary]

Passwords are read interactively (hidden input) or from the environment
variables SEED_ADMIN_PASSWORD and SEED_USER_PASSWORD. They are never accepted
as command-line arguments.
"""

import argparse
import getpass
import os
import sys
from pathlib import Path

import bcrypt


BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

import app as app_module  # noqa: E402


ADMIN_EMAIL = "admin@fraudvision.local"
USER_EMAIL = "user@fraudvision.local"


def password_strength_error(password):
    if len(password) < 12:
        return "au moins 12 caractères"
    checks = (
        (any(char.isupper() for char in password), "une majuscule"),
        (any(char.islower() for char in password), "une minuscule"),
        (any(char.isdigit() for char in password), "un chiffre"),
        (any(not char.isalnum() for char in password), "un caractère spécial"),
    )
    missing = [label for ok, label in checks if not ok]
    if missing:
        return ", ".join(missing)
    return None


def read_password(label, env_name):
    env_value = os.getenv(env_name)
    if env_value:
        password = env_value
    else:
        password = getpass.getpass(f"{label} : ")
        confirmation = getpass.getpass(f"Confirmer {label} : ")
        if password != confirmation:
            raise SystemExit("Les mots de passe ne correspondent pas.")

    error = password_strength_error(password)
    if error:
        raise SystemExit(f"Mot de passe trop faible ({label}) : {error}.")
    return password


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--temporary",
        action="store_true",
        help="Force le changement de mot de passe à la première connexion.",
    )
    args = parser.parse_args()

    admin_password = read_password("Mot de passe admin", "SEED_ADMIN_PASSWORD")
    user_password = read_password("Mot de passe user", "SEED_USER_PASSWORD")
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
                    must_change_password=args.temporary,
                )
                app_module.db.session.add(user)
            else:
                user.tenant_id = tenant.id
                user.password_hash = password_hash
                user.role = role
                user.is_active = True
                user.must_change_password = args.temporary

        app_module.db.session.commit()

    print("Comptes locaux prêts :")
    print(f"  admin : {ADMIN_EMAIL}")
    print(f"  user  : {USER_EMAIL}")
    if args.temporary:
        print("  Changement de mot de passe obligatoire à la première connexion.")


if __name__ == "__main__":
    main()
