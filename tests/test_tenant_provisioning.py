import sys
from pathlib import Path

import pytest


BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.tenant_provisioning import (  # noqa: E402
    ProvisioningError,
    provision_tenant,
)


def _provision(backend_app, slug, email, password="StrongPassword123!"):
    with backend_app.app.app_context():
        return provision_tenant(
            db=backend_app.db,
            tenant_model=backend_app.Tenant,
            user_model=backend_app.User,
            audit_model=backend_app.AuditLog,
            slug=slug,
            name=f"Tenant {slug}",
            admin_email=email,
            admin_password=password,
            password_strength_error=backend_app._password_strength_error,
        )


def test_provision_tenant_creates_admin_and_audit_atomically(backend_app):
    result = _provision(
        backend_app,
        "provision-success",
        "provision-admin@test.local",
    )

    assert result["tenant_slug"] == "provision-success"
    assert result["admin_email"] == "provision-admin@test.local"
    assert result["must_change_password"] is True

    with backend_app.app.app_context():
        tenant = backend_app.Tenant.query.filter_by(
            slug="provision-success"
        ).first()
        user = backend_app.User.query.filter_by(
            email="provision-admin@test.local"
        ).first()
        assert tenant is not None
        assert user is not None
        assert user.tenant_id == tenant.id
        assert user.role == "admin"
        assert user.must_change_password is True
        actions = {
            entry.action
            for entry in backend_app.AuditLog.query.filter_by(
                tenant_id=tenant.id
            ).all()
        }
        assert {"tenant.provisioned", "user.created"}.issubset(actions)


def test_provision_tenant_rejects_duplicate_and_weak_password(backend_app):
    _provision(
        backend_app,
        "provision-duplicate",
        "provision-duplicate@test.local",
    )

    with pytest.raises(ProvisioningError, match="slug"):
        _provision(
            backend_app,
            "provision-duplicate",
            "other-provision@test.local",
        )

    with pytest.raises(ProvisioningError, match="e-mail"):
        _provision(
            backend_app,
            "provision-other",
            "provision-duplicate@test.local",
        )

    with pytest.raises(ProvisioningError, match="trop faible"):
        _provision(
            backend_app,
            "provision-weak-password",
            "provision-weak@test.local",
            password="weak",
        )
