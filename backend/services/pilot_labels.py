"""Controlled import of partner-provided pilot labels."""

from __future__ import annotations

import csv


REQUIRED_COLUMNS = ("transaction_id", "analyst_verdict")
ALLOWED_VERDICTS = {"CONFIRMED_FRAUD", "FALSE_POSITIVE"}
MAX_IMPORT_ROWS = 100_000


class LabelImportFormatError(ValueError):
    pass


def parse_label_csv(stream):
    """Parse a CSV containing transaction_id and analyst_verdict columns."""
    reader = csv.DictReader(stream)
    if not reader.fieldnames:
        raise LabelImportFormatError("Le fichier CSV ne contient pas d'en-tête.")
    reader.fieldnames = [name.strip() for name in reader.fieldnames]
    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in reader.fieldnames
    ]
    if missing:
        raise LabelImportFormatError(
            "Colonnes obligatoires manquantes : " + ", ".join(missing)
        )

    rows = []
    errors = []
    seen_ids = set()
    for line_number, raw_row in enumerate(reader, start=2):
        if len(rows) + len(errors) >= MAX_IMPORT_ROWS:
            raise LabelImportFormatError(
                f"Le fichier dépasse la limite de {MAX_IMPORT_ROWS} lignes."
            )
        transaction_id = (raw_row.get("transaction_id") or "").strip()
        verdict = (raw_row.get("analyst_verdict") or "").strip().upper()

        if not transaction_id:
            errors.append(
                {"line": line_number, "reason": "transaction_id vide"}
            )
            continue
        if len(transaction_id) > 128:
            errors.append(
                {"line": line_number, "reason": "transaction_id trop long"}
            )
            continue
        if transaction_id in seen_ids:
            errors.append(
                {
                    "line": line_number,
                    "transaction_id": transaction_id,
                    "reason": "transaction_id dupliqué",
                }
            )
            continue
        if verdict not in ALLOWED_VERDICTS:
            errors.append(
                {
                    "line": line_number,
                    "transaction_id": transaction_id,
                    "reason": "analyst_verdict invalide",
                }
            )
            continue

        seen_ids.add(transaction_id)
        rows.append(
            {
                "transaction_id": transaction_id,
                "analyst_verdict": verdict,
            }
        )

    return rows, errors


def import_pilot_labels(
    *,
    db,
    evaluation_model,
    audit_model,
    tenant,
    rows,
    apply=False,
    chunk_size=500,
):
    """Match labels to tenant evaluations, optionally applying them."""
    matched_evaluations = {}
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start:start + chunk_size]
        ids = [row["transaction_id"] for row in chunk]
        evaluations = evaluation_model.query.filter(
            evaluation_model.tenant_id == tenant.slug,
            evaluation_model.transaction_id.in_(ids),
        ).all()
        matched_evaluations.update(
            {evaluation.transaction_id: evaluation for evaluation in evaluations}
        )

    updated = 0
    would_update = 0
    unchanged = 0
    not_found_count = 0
    not_found_preview = []

    for row in rows:
        transaction_id = row["transaction_id"]
        verdict = row["analyst_verdict"]
        evaluation = matched_evaluations.get(transaction_id)
        if evaluation is None:
            not_found_count += 1
            if len(not_found_preview) < 100:
                not_found_preview.append(transaction_id)
            continue
        if evaluation.analyst_verdict == verdict:
            unchanged += 1
            continue
        if not apply:
            would_update += 1
            continue

        previous_verdict = evaluation.analyst_verdict
        evaluation.analyst_verdict = verdict
        db.session.add(
            audit_model(
                tenant_id=tenant.id,
                actor_id=None,
                action="transaction.label_imported",
                resource_type="transaction",
                resource_id=transaction_id,
                metadata_json={
                    "analyst_verdict": verdict,
                    "previous_verdict": previous_verdict,
                    "source": "pilot_csv",
                },
            )
        )
        updated += 1

    if apply:
        db.session.commit()
    else:
        db.session.rollback()

    return {
        "tenant": tenant.slug,
        "dry_run": not apply,
        "rows_valid": len(rows),
        "matched": len(matched_evaluations),
        "would_update": would_update,
        "updated": updated,
        "unchanged": unchanged,
        "not_found_count": not_found_count,
        "not_found_preview": not_found_preview,
    }
