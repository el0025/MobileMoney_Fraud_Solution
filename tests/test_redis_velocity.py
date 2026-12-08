import sys
from pathlib import Path

import fakeredis
import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from services.redis_velocity import IdempotencyConflict, RedisVelocityService


def _payload(**overrides):
    payload = {
        "transaction_id": "txn-1",
        "operation_type": "P2P",
        "sender_id": "sender-1",
        "receiver_id": "receiver-1",
        "agent_id": None,
        "amount": 1000.0,
        "balance_before": 5000.0,
        "sim_age_hours": 48,
        "device_id": "device-1",
        "account_profile": "PARTICULIER",
        "is_new_beneficiary": False,
        "currency": "XOF",
        "country": "SN",
    }
    payload.update(overrides)
    return payload


def _response():
    return {"transaction_id": "txn-1", "decision": "APPROVE"}


def test_atomic_counters_and_ttl():
    client = fakeredis.FakeStrictRedis(decode_responses=True)
    service = RedisVelocityService(redis_client=client, tenant_id="test")

    service.process_transaction(_payload(), _response())

    count_key = "tenant:test:user:sender-1:txn_count_1h"
    amount_key = "tenant:test:user:sender-1:txn_amount_1h"
    assert client.get(count_key) == "1"
    assert float(client.get(amount_key)) == 1000.0
    assert 0 < client.ttl(count_key) <= 3600
    assert client.sismember(
        "tenant:test:user:sender-1:beneficiaries_7d",
        "receiver-1",
    )
    assert client.sismember(
        "tenant:test:device:device-1:accounts_24h",
        "sender-1",
    )


def test_new_beneficiary_counter_is_conditional():
    client = fakeredis.FakeStrictRedis(decode_responses=True)
    service = RedisVelocityService(redis_client=client, tenant_id="test")

    service.process_transaction(_payload(), _response())
    assert client.get(
        "tenant:test:user:sender-1:new_beneficiaries_24h"
    ) == "1"

    service.process_transaction(
        _payload(
            transaction_id="txn-2",
            receiver_id="receiver-1",
        ),
        _response(),
    )
    assert client.get(
        "tenant:test:user:sender-1:new_beneficiaries_24h"
    ) == "1"


def test_last_payin_updated_only_for_payin():
    client = fakeredis.FakeStrictRedis(decode_responses=True)
    service = RedisVelocityService(redis_client=client, tenant_id="test")

    service.process_transaction(
        _payload(
            operation_type="CASHOUT",
            agent_id="agent-1",
            receiver_id=None,
        ),
        _response(),
    )
    assert not client.exists("tenant:test:user:sender-1:last_payin")

    service.process_transaction(
        _payload(
            transaction_id="txn-payin",
            operation_type="PAYIN",
            receiver_id=None,
            agent_id=None,
        ),
        _response(),
    )
    last_payin = client.hgetall("tenant:test:user:sender-1:last_payin")
    assert last_payin["amount"] == "1000.0"
    assert "occurred_at" in last_payin


def test_idempotence_returns_cache_without_double_counting():
    client = fakeredis.FakeStrictRedis(decode_responses=True)
    service = RedisVelocityService(redis_client=client, tenant_id="test")
    payload = _payload()

    service.process_transaction(payload, _response())
    replayed, response = service.process_transaction(payload, _response())

    assert replayed is True
    assert response["transaction_id"] == "txn-1"
    assert client.get("tenant:test:user:sender-1:txn_count_1h") == "1"


def test_idempotence_conflict_on_modified_payload():
    client = fakeredis.FakeStrictRedis(decode_responses=True)
    service = RedisVelocityService(redis_client=client, tenant_id="test")

    service.process_transaction(_payload(), _response())
    with pytest.raises(IdempotencyConflict):
        service.process_transaction(
            _payload(amount=2000.0),
            _response(),
        )


def test_v2_predict_idempotence_endpoint(backend_app):
    client = fakeredis.FakeStrictRedis(decode_responses=True)
    backend_app.redis_velocity_service.redis_client = client
    app_client = backend_app.app.test_client()
    headers = {"x-api-key": "test-api-key"}
    payload = _payload(
        transaction_id="txn-v2-idempotent",
        amount=1000.0,
    )

    first = app_client.post(
        "/v2/predict",
        headers=headers,
        json=payload,
    )
    assert first.status_code == 200

    replay = app_client.post(
        "/v2/predict",
        headers=headers,
        json=payload,
    )
    assert replay.status_code == 200
    assert client.get(
        "tenant:default:user:sender-1:txn_count_1h"
    ) == "1"

    conflict = app_client.post(
        "/v2/predict",
        headers=headers,
        json=_payload(
            transaction_id="txn-v2-idempotent",
            amount=2000.0,
        ),
    )
    assert conflict.status_code == 409
