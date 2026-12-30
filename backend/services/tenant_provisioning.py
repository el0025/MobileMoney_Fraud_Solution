"""Secure operator-side provisioning of a new tenant."""

from __future__ import annotations

import re

import bcrypt
from sqlalchemy.exc import IntegrityError


SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")


class ProvisioningError(ValueError):
    """Raised when a tenant cannot be provisioned safely."""


def provision_tenant(
    *,
    db,
    tenant_model,
    user_model,
    audit_model,
    slug,
    name,
    admin_email,
    admin_password,
    password_strength_error,
):
    """Create a tenant and its first administrator atomically."""
    normalized_slug = str(slug or "").strip().lower()
    normalized_name = str(name or "").strip()
    normalized_email = str(admin_email or "").strip().lower()

    if not SLUG_PATTERN.fullmatch(normalized_slug):
        raise ProvisioningError(
            "Le slug doit contenir 2 à 63 caractères en minuscules, "
            "chiffres ou tirets."
        )
    if len(normalized_name) < 2 or len(normalized_name) > 120:
        raise ProvisioningError(
            "Le nom du tenant doit contenir entre 2 et 120 caractères."
        )
    if "@" not in normalized_email or len(normalized_email) > 255:
        raise ProvisioningError("Adresse e-mail administrateur invalide.")

    strength_error = password_strength_error(admin_password)
    if strength_error:
        raise ProvisioningError(f"Mot de passe administrateur trop faible : {strength_error}")

    if tenant_model.query.filter_by(slug=normalized_slug).first() is not None:
        raise ProvisioningError("Un tenant utilise déjà ce slug.")
    if user_model.query.filter_by(email=normalized_email).first() is not None:
        raise ProvisioningError("Un utilisateur utilise déjà cette adresse e-mail.")

    password_hash = bcrypt.hashpw(
        admin_password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")

    try:
        tenant = tenant_model(
            slug=normalized_slug,
            name=normalized_name,
            is_active=True,
        )
        db.session.add(tenant)
        db.session.flush()

        user = user_model(
            tenant_id=tenant.id,
            email=normalized_email,
            password_hash=password_hash,
            role="admin",
            is_active=True,
            must_change_password=True,
            mfa_enabled=False,
        )
        db.session.add(user)
        db.session.flush()

        db.session.add(
            audit_model(
                tenant_id=tenant.id,
                actor_id=None,
                action="tenant.provisioned",
                resource_type="tenant",
                resource_id=str(tenant.id),
                metadata_json={"slug": tenant.slug},
            )
        )
        db.session.add(
            audit_model(
                tenant_id=tenant.id,
                actor_id=None,
                action="user.created",
                resource_type="user",
                resource_id=str(user.id),
                metadata_json={
                    "role": "admin",
                    "must_change_password": True,
                    "source": "operator_provisioning",
                },
            )
        )
        db.session.commit()
    except IntegrityError as error:
        db.session.rollback()
        raise ProvisioningError(
            "Création impossible : le tenant ou l'e-mail existe déjà."
        ) from error
    except Exception:
        db.session.rollback()
        raise

    return {
        "tenant_id": tenant.id,
        "tenant_slug": tenant.slug,
        "tenant_name": tenant.name,
        "user_id": user.id,
        "admin_email": user.email,
        "must_change_password": True,
    }
