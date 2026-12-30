import datetime
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.data_retention import purge_expired_records  # noqa: E402


def _evaluation(backend_app, transaction_id, created_at):
    tenant = backend_app.ensure_default_tenant()
    return backend_app.FraudEvaluationV2(
        tenant_id=tenant.slug,
        transaction_id=transaction_id,
        operation_type="P2P",
        sender_id="retention-sender",
        receiver_id="retention-receiver",
        agent_id=None,
        amount=1000.0,
        currency="XOF",
        balance_before=5000.0,
        sim_age_hours=100,
        device_id="retention-device",
        account_profile="PARTICULIER",
        score=10,
        risk_level="LOW",
        decision="APPROVE",
        recommended_action="ALLOW",
        reasons=[],
        detectors={},
        created_at=created_at,
    )


def test_retention_dry_run_then_apply_only_removes_expired_data(backend_app):
    now = datetime.datetime.now(datetime.UTC).replace(tzinfo=None)
    old_date = now - datetime.timedelta(days=400)
    recent_date = now - datetime.timedelta(days=5)

    with backend_app.app.app_context():
        old_evaluation = _evaluation(
            backend_app,
            "retention-old-evaluation",
            old_date,
        )
        new_evaluation = _evaluation(
            backend_app,
            "retention-new-evaluation",
            recent_date,
        )
        old_audit = backend_app.AuditLog(
            action="retention.old_event",
            resource_type="test",
            created_at=old_date,
        )
        new_audit = backend_app.AuditLog(
            action="retention.recent_event",
            resource_type="test",
            created_at=recent_date,
        )
        old_token = backend_app.RevokedToken(
            token_hash="a" * 64,
            token_type="access",
            expires_at=old_date,
            reason="test",
        )
        new_token = backend_app.RevokedToken(
            token_hash="b" * 64,
            token_type="access",
            expires_at=recent_date,
            reason="test",
        )
        backend_app.db.session.add_all(
            [
                old_evaluation,
                new_evaluation,
                old_audit,
                new_audit,
                old_token,
                new_token,
            ]
        )
        backend_app.db.session.commit()

        dry_run = purge_expired_records(
            db=backend_app.db,
            evaluation_model=backend_app.FraudEvaluationV2,
            audit_model=backend_app.AuditLog,
            revoked_token_model=backend_app.RevokedToken,
            evaluation_days=365,
            audit_days=365,
            revoked_token_days=30,
            apply=False,
            now=now,
        )
        assert dry_run["dry_run"] is True
        assert dry_run["deleted"] == {
            "evaluations": 0,
            "audit_logs": 0,
            "revoked_tokens": 0,
        }
        assert backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="retention-old-evaluation"
        ).first() is not None

        applied = purge_expired_records(
            db=backend_app.db,
            evaluation_model=backend_app.FraudEvaluationV2,
            audit_model=backend_app.AuditLog,
            revoked_token_model=backend_app.RevokedToken,
            evaluation_days=365,
            audit_days=365,
            revoked_token_days=30,
            apply=True,
            now=now,
        )
        assert applied["dry_run"] is False
        assert applied["deleted"]["evaluations"] >= 1
        assert applied["deleted"]["audit_logs"] >= 1
        assert applied["deleted"]["revoked_tokens"] >= 1

        assert backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="retention-old-evaluation"
        ).first() is None
        assert backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="retention-new-evaluation"
        ).first() is not None
        assert backend_app.AuditLog.query.filter_by(
            action="retention.old_event"
        ).first() is None
        assert backend_app.AuditLog.query.filter_by(
            action="retention.recent_event"
        ).first() is not None
        assert backend_app.RevokedToken.query.filter_by(
            token_hash="a" * 64
        ).first() is None
        assert backend_app.RevokedToken.query.filter_by(
            token_hash="b" * 64
        ).first() is not None
        assert backend_app.AuditLog.query.filter_by(
            action="data.retention_purged"
        ).first() is not None
