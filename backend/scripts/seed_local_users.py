"""Create or reset local admin and user accounts for manual validation.

Usage (from backend/):
    python scripts/seed_local_users.py [password]
"""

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
PASSWORD = sys.argv[1] if len(sys.argv) > 1 else "LocalAdmin123!"


with app_module.app.app_context():
    app_module.db.create_all()
    tenant = app_module.ensure_default_tenant()

    password_hash = bcrypt.hashpw(
        PASSWORD.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")

    for email, role in (
        (ADMIN_EMAIL, "admin"),
        (USER_EMAIL, "user"),
    ):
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
print(f"  admin : {ADMIN_EMAIL}")
print(f"  user  : {USER_EMAIL}")
print(f"  mot de passe : {PASSWORD}")
