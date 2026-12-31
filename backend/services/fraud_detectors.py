"""Mobile Money fraud detectors and decision aggregation."""

from __future__ import annotations

import os
from datetime import datetime, timezone


DEFAULT_THRESHOLDS = {
    "high_amount": 300.0,
    "very_high_amount": 1000.0,
}

CURRENCY_THRESHOLDS = {
    "CDF": {"high_amount": 1_000_000.0, "very_high_amount": 3_000_000.0},
    "XOF": {"high_amount": 150_000.0, "very_high_amount": 500_000.0},
    "XAF": {"high_amount": 150_000.0, "very_high_amount": 500_000.0},
    "GHS": {"high_amount": 3_000.0, "very_high_amount": 10_000.0},
    "NGN": {"high_amount": 250_000.0, "very_high_amount": 1_000_000.0},
    "KES": {"high_amount": 30_000.0, "very_high_amount": 100_000.0},
    "USD": {"high_amount": 300.0, "very_high_amount": 1_000.0},
    "EUR": {"high_amount": 300.0, "very_high_amount": 1_000.0},
}

OUTGOING_OPERATIONS = {"CASHOUT", "PAYOUT", "P2P"}
AGENT_OPERATIONS = {"CASHOUT", "PAYOUT"}

SEVERITY_ORDER = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}


def get_currency_thresholds(currency):
    thresholds = dict(DEFAULT_THRESHOLDS)
    normalized_currency = str(currency or "").upper()
    thresholds.update(CURRENCY_THRESHOLDS.get(normalized_currency, {}))
    for key in ("high_amount", "very_high_amount"):
        env_name = f"FRAUD_{normalized_currency}_{key.upper()}"
        raw_value = os.getenv(env_name)
        if raw_value is None:
            continue
        try:
            override = float(raw_value)
        except ValueError:
            continue
        if override > 0:
            thresholds[key] = override
    return thresholds


def _as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _parse_datetime(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _is_night_hours(payload):
    occurred_at = _parse_datetime(payload.get("occurred_at"))
    if occurred_at is None:
        return False
    return occurred_at.hour >= 23 or occurred_at.hour < 5


def _drain_ratio(payload):
    amount = _as_float(payload.get("amount"))
    balance_before = _as_float(payload.get("balance_before"))
    if balance_before <= 0:
        return 0.0
    return amount / balance_before


def _detector_result(triggered=False, score=0.0, signals=None, reasons=None):
    return {
        "triggered": triggered,
        "score": round(min(max(float(score), 0.0), 1.0), 4),
        "signals": signals or [],
        "reasons": reasons or [],
    }


def _beneficiary_signals(payload, snapshot):
    declared_new = bool(payload.get("is_new_beneficiary"))
    observed_new = bool(snapshot["sender"].get("is_new_beneficiary"))
    signals = []
    if declared_new:
        signals.append("NEW_BENEFICIARY_DECLARED")
    if observed_new:
        signals.append("BENEFICIARY_NOT_RECENTLY_OBSERVED")
    return declared_new or observed_new, signals


def detect_pass_through(payload, snapshot):
    operation_type = payload["operation_type"]
    if operation_type not in OUTGOING_OPERATIONS:
        return _detector_result()

    last_payin = snapshot["sender"].get("last_payin") or {}
    if not last_payin:
        return _detector_result()

    last_payin_time = _parse_datetime(last_payin.get("occurred_at"))
    current_time = _parse_datetime(payload.get("occurred_at")) or datetime.now(
        timezone.utc
    )
    if last_payin_time is None:
        return _detector_result()
    elapsed_minutes = (current_time - last_payin_time).total_seconds() / 60
    last_payin_amount = _as_float(last_payin.get("amount"))
    if (
        elapsed_minutes < 0
        or elapsed_minutes > 10
        or last_payin_amount <= 0
        or _as_float(payload.get("amount")) / last_payin_amount < 0.8
    ):
        return _detector_result()

    score = 0.7
    signals = ["RAPID_CASHOUT_AFTER_PAYIN"]
    reasons = [
        {
            "code": "RAPID_CASHOUT_AFTER_PAYIN",
            "severity": "HIGH",
            "message": "Retrait rapide après un dépôt récent",
        }
    ]

    if _drain_ratio(payload) >= 0.85:
        score += 0.4
        signals.append("BALANCE_DRAIN")
        reasons.append(
            {
                "code": "BALANCE_DRAIN",
                "severity": "HIGH",
                "message": "Vidange quasi totale du solde",
            }
        )

    if int(payload.get("sim_age_hours", 0)) < 48:
        score += 0.2
        signals.append("SIM_RECENTE")

    beneficiary_is_new, beneficiary_signals = _beneficiary_signals(
        payload,
        snapshot,
    )
    if beneficiary_is_new:
        score += 0.15
        signals.extend(beneficiary_signals)

    triggered = score >= 0.45
    return _detector_result(triggered, score, signals, reasons)


def detect_sim_swap(payload, snapshot):
    score = 0.0
    signals = []
    reasons = []

    sim_age_hours = int(payload.get("sim_age_hours", 0))
    if sim_age_hours < 24:
        score += 0.55
        signals.append("SIM_SWAP_RECENT")
        reasons.append(
            {
                "code": "SIM_SWAP_RECENT",
                "severity": "HIGH",
                "message": "SIM très récente",
            }
        )
    elif sim_age_hours < 72:
        score += 0.25
        signals.append("SIM_SWAP_RECENT")

    sender = snapshot["sender"]
    if sender.get("sim_changes_24h", 0) > 0:
        score += 0.25
        signals.append("SIM_CHANGE_REPEATED")
    if sender.get("password_resets_24h", 0) > 0:
        score += 0.2
        signals.append("PASSWORD_RESET_RECENT")
    if snapshot["device"].get("accounts_24h", 0) > 1:
        score += 0.15
        signals.append("MULTI_ACCOUNT_DEVICE")
    if snapshot["device"].get("failed_auths_1h", 0) >= 3:
        score += 0.2
        signals.append("FAILED_AUTHS_SPIKE")
    if payload["operation_type"] in OUTGOING_OPERATIONS:
        score += 0.15

    triggered = score >= 0.5
    if triggered and "SIM_SWAP_RECENT" not in signals:
        signals.append("SIM_SWAP_RECENT")
        reasons.append(
            {
                "code": "SIM_SWAP_RECENT",
                "severity": "MEDIUM",
                "message": "Indicateurs de détournement de compte",
            }
        )

    return _detector_result(triggered, score, signals, reasons)


def detect_social_engineering(payload, snapshot):
    if payload["operation_type"] not in {"P2P", "PAYOUT"}:
        return _detector_result()

    profile = payload.get("account_profile")
    if profile == "COMMERCANT":
        new_beneficiaries = snapshot["sender"].get("new_beneficiaries_24h", 0)
        txn_count = snapshot["sender"].get("txn_count_1h", 0)
        triggered = new_beneficiaries >= 10 and txn_count >= 30
        reasons = (
            [
                {
                    "code": "HIGH_NEW_BENEFICIARY_VELOCITY",
                    "severity": "MEDIUM",
                    "message": "Volume inhabituel de nouveaux bénéficiaires",
                }
            ]
            if triggered
            else []
        )
        return _detector_result(
            triggered,
            0.5 if triggered else 0.0,
            ["HIGH_NEW_BENEFICIARY_VELOCITY"] if triggered else [],
            reasons,
        )

    score = 0.0
    signals = []
    reasons = []
    thresholds = get_currency_thresholds(payload.get("currency"))
    amount = _as_float(payload.get("amount"))

    beneficiary_is_new, beneficiary_signals = _beneficiary_signals(
        payload,
        snapshot,
    )
    if beneficiary_is_new:
        score += 0.35
        signals.extend(beneficiary_signals)
        if payload.get("is_new_beneficiary"):
            reasons.append(
                {
                    "code": "NEW_BENEFICIARY_DECLARED",
                    "severity": "MEDIUM",
                    "message": "Nouveau bénéficiaire déclaré par le partenaire",
                }
            )
        if snapshot["sender"].get("is_new_beneficiary"):
            reasons.append(
                {
                    "code": "BENEFICIARY_NOT_RECENTLY_OBSERVED",
                    "severity": "MEDIUM",
                    "message": (
                        "Bénéficiaire non observé sur les 7 derniers jours"
                    ),
                }
            )
        if amount >= thresholds["very_high_amount"]:
            score += 0.35
            signals.append("NEW_BENEFICIARY_HIGH_AMOUNT")
            reasons.append(
                {
                    "code": "NEW_BENEFICIARY_HIGH_AMOUNT",
                    "severity": "HIGH",
                    "message": (
                        "Nouveau bénéficiaire avec montant très élevé"
                    ),
                }
            )
        elif amount >= thresholds["high_amount"]:
            score += 0.2
            signals.append("NEW_BENEFICIARY_HIGH_AMOUNT")
            reasons.append(
                {
                    "code": "NEW_BENEFICIARY_HIGH_AMOUNT",
                    "severity": "MEDIUM",
                    "message": "Nouveau bénéficiaire avec montant élevé",
                }
            )

    if _drain_ratio(payload) >= 0.8:
        score += 0.25
        signals.append("SUDDEN_BALANCE_DRAIN")
        reasons.append(
            {
                "code": "SUDDEN_BALANCE_DRAIN",
                "severity": "MEDIUM",
                "message": "Vidange quasi totale du solde",
            }
        )

    if snapshot["sender"].get("new_beneficiaries_24h", 0) >= 2:
        score += 0.2
        signals.append("HIGH_NEW_BENEFICIARY_VELOCITY")
        reasons.append(
            {
                "code": "HIGH_NEW_BENEFICIARY_VELOCITY",
                "severity": "MEDIUM",
                "message": "Plusieurs nouveaux bénéficiaires en 24 heures",
            }
        )

    if snapshot["sender"].get("txn_amount_1h", 0) > thresholds["high_amount"] * 2:
        score += 0.2
        signals.append("ABNORMAL_AMOUNT_VELOCITY")
        reasons.append(
            {
                "code": "ABNORMAL_AMOUNT_VELOCITY",
                "severity": "MEDIUM",
                "message": "Montant cumulé inhabituel sur une heure",
            }
        )

    if _is_night_hours(payload):
        score += 0.2
        signals.append("NIGHT_NEW_BENEFICIARY")
        reasons.append(
            {
                "code": "NIGHT_NEW_BENEFICIARY",
                "severity": "MEDIUM",
                "message": "Opération nocturne vers un bénéficiaire récent",
            }
        )

    triggered = score >= 0.5
    return _detector_result(triggered, score, signals, reasons)


def detect_agent_collusion(payload, snapshot):
    if payload.get("agent_id") is None or payload["operation_type"] not in AGENT_OPERATIONS:
        return _detector_result()

    agent = snapshot["agent"]
    thresholds = get_currency_thresholds(payload.get("currency"))
    amount = _as_float(payload.get("amount"))

    score = 0.0
    signals = []
    reasons = []

    if agent.get("reversals_24h", 0) >= 3:
        score += 0.5
        signals.append("AGENT_HIGH_REVERSALS")
        reasons.append(
            {
                "code": "AGENT_HIGH_REVERSALS",
                "severity": "HIGH",
                "message": "Nombre anormal de reversals agent",
            }
        )
    if agent.get("high_value_cashouts_1h", 0) >= 3:
        score += 0.4
        signals.append("AGENT_CASHOUT_SPIKE")
    if agent.get("cashout_amount_1h", 0) > thresholds["high_amount"] * 3:
        score += 0.3
        signals.append("AGENT_CASHOUT_SPIKE")
    if agent.get("new_senders_7d", 0) >= 5:
        score += 0.3
        signals.append("AGENT_NEW_SENDERS_SURGE")

    high_amount = thresholds["high_amount"]
    if high_amount > 0 and high_amount * 0.8 <= amount <= high_amount * 0.99:
        score += 0.25
        signals.append("SMURFING_PATTERN")

    triggered = score >= 0.5
    return _detector_result(triggered, score, signals, reasons)


def run_detectors(payload, snapshot):
    detectors = {
        "pass_through": detect_pass_through(payload, snapshot),
        "sim_swap": detect_sim_swap(payload, snapshot),
        "social_engineering": detect_social_engineering(payload, snapshot),
        "agent_collusion": detect_agent_collusion(payload, snapshot),
    }

    reasons = {}
    for detector in detectors.values():
        if not detector["triggered"]:
            continue
        for reason in detector["reasons"]:
            if reason["code"] not in reasons:
                reasons[reason["code"]] = reason

    sorted_reasons = sorted(
        reasons.values(),
        key=lambda reason: SEVERITY_ORDER.get(reason["severity"], 0),
        reverse=True,
    )

    return detectors, sorted_reasons


def aggregate_decision(detectors, reasons):
    triggered_detectors = [
        detector for detector in detectors.values() if detector["triggered"]
    ]
    max_score = max(
        (
            detector["score"]
            for detector in triggered_detectors
        ),
        default=0.0,
    )

    bonus = 0
    if len(triggered_detectors) > 1:
        bonus = min(15, (len(triggered_detectors) - 1) * 10)

    score = int(round(min(100.0, max_score * 100 + bonus)))
    review_threshold = int(os.getenv("REVIEW_THRESHOLD", "45"))
    decline_threshold = int(os.getenv("DECLINE_THRESHOLD", "75"))

    if score >= decline_threshold:
        risk_level = "CRITICAL"
        decision = "DECLINE"
        recommended_action = "BLOCK"
    elif score >= review_threshold:
        risk_level = "HIGH" if score >= 65 else "MEDIUM"
        decision = "REVIEW"
        recommended_action = "STEP_UP"
    else:
        risk_level = "LOW"
        decision = "APPROVE"
        recommended_action = "ALLOW"

    return {
        "score": score,
        "risk_level": risk_level,
        "decision": decision,
        "recommended_action": recommended_action,
    }
