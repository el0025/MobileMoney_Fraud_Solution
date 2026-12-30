import io
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.pilot_labels import (  # noqa: E402
    LabelImportFormatError,
    import_pilot_labels,
    parse_label_csv,
)


def _evaluation(backend_app, tenant_id, transaction_id, decision):
    return backend_app.FraudEvaluationV2(
        tenant_id=tenant_id,
        transaction_id=transaction_id,
        operation_type="P2P",
        sender_id="label-sender",
        receiver_id="label-receiver",
        agent_id=None,
        amount=1000.0,
        currency="XOF",
        balance_before=5000.0,
        sim_age_hours=100,
        device_id="label-device",
        account_profile="PARTICULIER",
        score=10 if decision == "APPROVE" else 70,
        risk_level="LOW" if decision == "APPROVE" else "HIGH",
        decision=decision,
        recommended_action=(
            "ALLOW" if decision == "APPROVE" else "STEP_UP"
        ),
        reasons=[],
        detectors={},
    )


def test_parse_label_csv_validates_columns_rows_and_duplicates():
    valid, errors = parse_label_csv(
        io.StringIO(
            "transaction_id,analyst_verdict\n"
            "txn-1,CONFIRMED_FRAUD\n"
            "txn-2,false_positive\n"
        )
    )
    assert valid == [
        {"transaction_id": "txn-1", "analyst_verdict": "CONFIRMED_FRAUD"},
        {"transaction_id": "txn-2", "analyst_verdict": "FALSE_POSITIVE"},
    ]
    assert errors == []

    valid, errors = parse_label_csv(
        io.StringIO(
            "transaction_id,analyst_verdict\n"
            "txn-1,CONFIRMED_FRAUD\n"
            "txn-1,FALSE_POSITIVE\n"
            "txn-3,UNKNOWN\n"
            ",FALSE_POSITIVE\n"
        )
    )
    assert len(valid) == 1
    assert len(errors) == 3
    assert {error["reason"] for error in errors} == {
        "transaction_id dupliqué",
        "analyst_verdict invalide",
        "transaction_id vide",
    }

    try:
        parse_label_csv(io.StringIO("transaction_id\nmissing\n"))
    except LabelImportFormatError as error:
        assert "analyst_verdict" in str(error)
    else:
        raise AssertionError("Le CSV sans verdict aurait dû être refusé.")


def test_import_labels_dry_run_then_apply_with_audit(backend_app):
    with backend_app.app.app_context():
        tenant = backend_app.Tenant(
            slug="pilot-label-tenant",
            name="Pilot labels",
        )
        backend_app.db.session.add(tenant)
        backend_app.db.session.flush()
        backend_app.db.session.add_all(
            [
                _evaluation(
                    backend_app,
                    tenant.slug,
                    "label-txn-fn",
                    "APPROVE",
                ),
                _evaluation(
                    backend_app,
                    tenant.slug,
                    "label-txn-fp",
                    "REVIEW",
                ),
            ]
        )
        backend_app.db.session.commit()

        rows = [
            {
                "transaction_id": "label-txn-fn",
                "analyst_verdict": "CONFIRMED_FRAUD",
            },
            {
                "transaction_id": "label-txn-fp",
                "analyst_verdict": "FALSE_POSITIVE",
            },
            {
                "transaction_id": "label-missing",
                "analyst_verdict": "CONFIRMED_FRAUD",
            },
        ]

        dry_run = import_pilot_labels(
            db=backend_app.db,
            evaluation_model=backend_app.FraudEvaluationV2,
            audit_model=backend_app.AuditLog,
            tenant=tenant,
            rows=rows,
            apply=False,
        )
        assert dry_run["dry_run"] is True
        assert dry_run["would_update"] == 2
        assert dry_run["updated"] == 0
        assert dry_run["not_found_count"] == 1

        unchanged = backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="label-txn-fn"
        ).first()
        assert unchanged.analyst_verdict is None

        applied = import_pilot_labels(
            db=backend_app.db,
            evaluation_model=backend_app.FraudEvaluationV2,
            audit_model=backend_app.AuditLog,
            tenant=tenant,
            rows=rows,
            apply=True,
        )
        assert applied["updated"] == 2
        assert applied["not_found_count"] == 1

        fn = backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="label-txn-fn"
        ).first()
        fp = backend_app.FraudEvaluationV2.query.filter_by(
            transaction_id="label-txn-fp"
        ).first()
        assert fn.analyst_verdict == "CONFIRMED_FRAUD"
        assert fp.analyst_verdict == "FALSE_POSITIVE"
        audit_actions = [
            entry.action
            for entry in backend_app.AuditLog.query.filter_by(
                tenant_id=tenant.id
            ).all()
        ]
        assert audit_actions.count("transaction.label_imported") == 2
