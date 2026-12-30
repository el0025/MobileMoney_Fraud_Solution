"""Retention policy helpers for operational data."""

from __future__ import annotations

import datetime


DEFAULT_RETENTION_DAYS = {
    "evaluations": 730,
    "audit_logs": 1825,
    "revoked_tokens": 30,
}


def validate_retention_days(days):
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise ValueError("La rétention doit être un entier supérieur ou égal à 1 jour.")
    return days


def _cutoff(now, days):
    return now - datetime.timedelta(days=validate_retention_days(days))


def purge_expired_records(
    *,
    db,
    evaluation_model,
    audit_model,
    revoked_token_model,
    evaluation_days,
    audit_days,
    revoked_token_days,
    apply=False,
    now=None,
):
    """Count or delete records older than the configured retention windows."""
    current_time = now or datetime.datetime.now(datetime.UTC).replace(tzinfo=None)
    cutoffs = {
        "evaluations": _cutoff(current_time, evaluation_days),
        "audit_logs": _cutoff(current_time, audit_days),
        "revoked_tokens": _cutoff(current_time, revoked_token_days),
    }

    queries = {
        "evaluations": evaluation_model.query.filter(
            evaluation_model.created_at < cutoffs["evaluations"]
        ),
        "audit_logs": audit_model.query.filter(
            audit_model.created_at < cutoffs["audit_logs"]
        ),
        "revoked_tokens": revoked_token_model.query.filter(
            revoked_token_model.expires_at < cutoffs["revoked_tokens"]
        ),
    }

    counts = {}
    if not apply:
        for name, query in queries.items():
            counts[name] = query.count()
        db.session.rollback()
        return {
            "dry_run": True,
            "cutoffs": {
                name: value.isoformat() + "Z"
                for name, value in cutoffs.items()
            },
            "matched": counts,
            "deleted": {name: 0 for name in counts},
        }

    for name, query in queries.items():
        counts[name] = query.delete(synchronize_session=False)

    if any(counts.values()):
        db.session.add(
            audit_model(
                tenant_id=None,
                actor_id=None,
                action="data.retention_purged",
                resource_type="system",
                resource_id="retention",
                metadata_json={"deleted": counts},
            )
        )
    db.session.commit()
    return {
        "dry_run": False,
        "cutoffs": {
            name: value.isoformat() + "Z"
            for name, value in cutoffs.items()
        },
        "matched": counts,
        "deleted": counts,
    }
