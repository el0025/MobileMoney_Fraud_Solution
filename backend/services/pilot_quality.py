"""Quality metrics for a fraud-detection pilot."""

from __future__ import annotations


VALID_VERDICTS = {"CONFIRMED_FRAUD", "FALSE_POSITIVE"}
POSITIVE_DECISIONS = {"REVIEW", "DECLINE"}
MINIMUM_RECOMMENDED_SAMPLE = 30


def _ratio(numerator, denominator):
    if denominator <= 0:
        return None
    return round(float(numerator) / float(denominator), 4)


def compute_pilot_quality(
    rows,
    *,
    tenant_id=None,
    minimum_recommended_sample=MINIMUM_RECOMMENDED_SAMPLE,
):
    """Build a confusion matrix from evaluations carrying analyst labels."""
    decisions = {"APPROVE": 0, "REVIEW": 0, "DECLINE": 0}
    confirmed_fraud = 0
    false_positive_labels = 0
    true_positive = 0
    false_negative = 0
    false_positive = 0
    true_negative = 0
    ignored_labels = 0

    materialized = list(rows)
    for decision, analyst_verdict in materialized:
        decisions[decision] = decisions.get(decision, 0) + 1
        if analyst_verdict is None:
            continue
        if analyst_verdict not in VALID_VERDICTS:
            ignored_labels += 1
            continue

        predicted_fraud = decision in POSITIVE_DECISIONS
        if analyst_verdict == "CONFIRMED_FRAUD":
            confirmed_fraud += 1
            if predicted_fraud:
                true_positive += 1
            else:
                false_negative += 1
        else:
            false_positive_labels += 1
            if predicted_fraud:
                false_positive += 1
            else:
                true_negative += 1

    total = len(materialized)
    labeled = confirmed_fraud + false_positive_labels
    unlabeled = total - labeled
    sample_sufficient = labeled >= minimum_recommended_sample

    if labeled == 0:
        warning = (
            "Aucune transaction qualifiée : Recall et taux de faux positifs "
            "ne peuvent pas encore être calculés."
        )
    elif not sample_sufficient:
        warning = (
            f"Échantillon faible ({labeled} transactions qualifiées). "
            f"Au moins {minimum_recommended_sample} qualifications sont "
            "recommandées avant d'interpréter les ratios."
        )
    else:
        warning = None

    return {
        "tenant_id": tenant_id,
        "total_evaluated": total,
        "labeled": labeled,
        "unlabeled": unlabeled,
        "ignored_labels": ignored_labels,
        "labeled_coverage": _ratio(labeled, total) or 0.0,
        "labels": {
            "confirmed_fraud": confirmed_fraud,
            "false_positive": false_positive_labels,
        },
        "decisions": decisions,
        "positive_decisions": sorted(POSITIVE_DECISIONS),
        "confusion_matrix": {
            "true_positive": true_positive,
            "false_negative": false_negative,
            "false_positive": false_positive,
            "true_negative": true_negative,
        },
        "metrics": {
            "recall": _ratio(true_positive, true_positive + false_negative),
            "precision": _ratio(true_positive, true_positive + false_positive),
            "false_positive_rate": _ratio(
                false_positive,
                false_positive + true_negative,
            ),
            "specificity": _ratio(
                true_negative,
                true_negative + false_positive,
            ),
        },
        "sample": {
            "sufficient": sample_sufficient,
            "minimum_recommended": minimum_recommended_sample,
            "warning": warning,
        },
    }
