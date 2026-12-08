import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from services.fraud_detectors import aggregate_decision, run_detectors


def _payload(**overrides):
    payload = {
        "transaction_id": "txn-detector",
        "operation_type": "P2P",
        "sender_id": "sender-1",
        "receiver_id": "receiver-1",
        "agent_id": None,
        "amount": 100.0,
        "balance_before": 500.0,
        "sim_age_hours": 200,
        "device_id": "device-1",
        "account_profile": "PARTICULIER",
        "is_new_beneficiary": False,
        "currency": "XOF",
        "country": "SN",
    }
    payload.update(overrides)
    return payload


def _snapshot(**overrides):
    snapshot = {
        "sender": {
            "txn_count_1h": 0,
            "txn_amount_1h": 0.0,
            "new_beneficiaries_24h": 0,
            "sim_changes_24h": 0,
            "password_resets_24h": 0,
            "beneficiaries_7d": set(),
            "is_new_beneficiary": False,
            "last_payin": {},
        },
        "device": {
            "accounts_24h": 1,
            "failed_auths_1h": 0,
        },
        "agent": {
            "reversals_24h": 0,
            "cashout_amount_1h": 0.0,
            "high_value_cashouts_1h": 0,
            "senders_24h": 0,
            "new_senders_7d": 0,
        },
    }
    snapshot.update(overrides)
    return snapshot


def _run(payload, snapshot):
    detectors, reasons = run_detectors(payload, snapshot)
    decision = aggregate_decision(detectors, reasons)
    return detectors, reasons, decision


def test_legitimate_transaction_is_approved():
    detectors, reasons, decision = _run(_payload(), _snapshot())

    assert decision["decision"] == "APPROVE"
    assert decision["recommended_action"] == "ALLOW"
    assert decision["score"] < 45
    assert reasons == []
    assert not any(detector["triggered"] for detector in detectors.values())


def test_pass_through_after_recent_payin():
    occurred_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    snapshot = _snapshot(
        sender={
            **_snapshot()["sender"],
            "last_payin": {
                "amount": "100000",
                "occurred_at": occurred_at.isoformat(),
            },
        }
    )
    payload = _payload(
        operation_type="CASHOUT",
        receiver_id=None,
        agent_id="agent-1",
        amount=90000.0,
        balance_before=100000.0,
        sim_age_hours=6,
        is_new_beneficiary=True,
    )

    detectors, _, decision = _run(payload, snapshot)

    assert detectors["pass_through"]["triggered"] is True
    assert "RAPID_CASHOUT_AFTER_PAYIN" in detectors["pass_through"]["signals"]
    assert decision["decision"] in {"REVIEW", "DECLINE"}


def test_sim_swap_blocks_payout():
    snapshot = _snapshot(
        sender={
            **_snapshot()["sender"],
            "sim_changes_24h": 1,
            "password_resets_24h": 1,
        },
        device={
            "accounts_24h": 2,
            "failed_auths_1h": 3,
        },
    )
    payload = _payload(
        operation_type="PAYOUT",
        receiver_id="receiver-2",
        agent_id="agent-2",
        sim_age_hours=6,
        amount=100000.0,
        balance_before=120000.0,
    )

    detectors, _, decision = _run(payload, snapshot)

    assert detectors["sim_swap"]["triggered"] is True
    assert decision["decision"] == "DECLINE"
    assert decision["recommended_action"] == "BLOCK"


def test_social_engineering_night_new_beneficiary():
    snapshot = _snapshot(
        sender={
            **_snapshot()["sender"],
            "new_beneficiaries_24h": 2,
            "txn_amount_1h": 400000.0,
        }
    )
    payload = _payload(
        operation_type="P2P",
        amount=135000.0,
        balance_before=150000.0,
        is_new_beneficiary=True,
        occurred_at="2026-12-08T02:00:00Z",
    )

    detectors, _, decision = _run(payload, snapshot)

    assert detectors["social_engineering"]["triggered"] is True
    assert decision["decision"] in {"REVIEW", "DECLINE"}


def test_commercant_informal_economy_remains_approved():
    payload = _payload(
        account_profile="COMMERCANT",
        is_new_beneficiary=True,
        amount=150000.0,
        balance_before=500000.0,
        occurred_at="2026-12-08T02:00:00Z",
    )

    detectors, _, decision = _run(payload, _snapshot())

    assert detectors["social_engineering"]["triggered"] is False
    assert decision["decision"] == "APPROVE"


def test_agent_collusion_triggers_on_fractional_cashouts():
    snapshot = _snapshot(
        agent={
            "reversals_24h": 4,
            "cashout_amount_1h": 500000.0,
            "high_value_cashouts_1h": 4,
            "senders_24h": 8,
            "new_senders_7d": 6,
        }
    )
    payload = _payload(
        operation_type="CASHOUT",
        receiver_id=None,
        agent_id="agent-collusion",
        amount=135000.0,
        balance_before=150000.0,
    )

    detectors, _, decision = _run(payload, snapshot)

    assert detectors["agent_collusion"]["triggered"] is True
    assert "SMURFING_PATTERN" in detectors["agent_collusion"]["signals"]
    assert decision["decision"] in {"REVIEW", "DECLINE"}
