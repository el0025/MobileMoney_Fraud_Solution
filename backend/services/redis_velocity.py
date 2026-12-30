"""Atomic Redis velocity counters and /v2/predict idempotence."""

from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path


_CONNECTION_POOLS = {}
_CONNECTION_POOLS_LOCK = threading.Lock()


class IdempotencyConflict(Exception):
    pass


class RedisVelocityService:
    def __init__(self, redis_client=None, tenant_id="default", redis_url=None):
        self.tenant_id = tenant_id
        self.redis_client = redis_client or self._build_client(redis_url)

    @staticmethod
    def _build_client(redis_url=None):
        if not redis_url:
            file_path = os.getenv("REDIS_URL_FILE")
            if file_path:
                redis_url = Path(file_path).read_text(
                    encoding="utf-8"
                ).strip()
        redis_url = redis_url or os.getenv("REDIS_URL")
        if redis_url:
            import redis

            with _CONNECTION_POOLS_LOCK:
                pool = _CONNECTION_POOLS.get(redis_url)
                if pool is None:
                    pool = redis.ConnectionPool.from_url(
                        redis_url,
                        decode_responses=True,
                    )
                    _CONNECTION_POOLS[redis_url] = pool

            return redis.Redis(connection_pool=pool)

        try:
            import fakeredis

            return fakeredis.FakeStrictRedis(decode_responses=True)
        except ImportError as error:
            raise RuntimeError(
                "REDIS_URL is required when fakeredis is unavailable"
            ) from error

    def _key(self, *parts):
        return f"tenant:{self.tenant_id}:" + ":".join(parts)

    def _idempotency_key(self, transaction_id):
        return self._key("txn", transaction_id, "response")

    @staticmethod
    def _payload_hash(payload):
        canonical = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def get_velocity_snapshot(self, payload):
        sender_id = payload["sender_id"]
        receiver_id = payload.get("receiver_id")
        agent_id = payload.get("agent_id")
        device_id = payload["device_id"]

        sender_prefix = self._key("user", sender_id)
        device_prefix = self._key("device", device_id)

        sender = {
            "txn_count_1h": int(
                self.redis_client.get(f"{sender_prefix}:txn_count_1h")
                or 0
            ),
            "txn_amount_1h": float(
                self.redis_client.get(f"{sender_prefix}:txn_amount_1h")
                or 0
            ),
            "new_beneficiaries_24h": int(
                self.redis_client.get(
                    f"{sender_prefix}:new_beneficiaries_24h"
                )
                or 0
            ),
            "sim_changes_24h": int(
                self.redis_client.get(f"{sender_prefix}:sim_changes_24h")
                or 0
            ),
            "password_resets_24h": int(
                self.redis_client.get(
                    f"{sender_prefix}:password_resets_24h"
                )
                or 0
            ),
            "beneficiaries_7d": self.redis_client.smembers(
                f"{sender_prefix}:beneficiaries_7d"
            )
            or set(),
            "last_payin": self.redis_client.hgetall(
                f"{sender_prefix}:last_payin"
            )
            or {},
        }
        if receiver_id:
            sender["is_new_beneficiary"] = not self.redis_client.sismember(
                f"{sender_prefix}:beneficiaries_7d",
                receiver_id,
            )
        else:
            sender["is_new_beneficiary"] = False

        device = {
            "accounts_24h": self.redis_client.scard(
                f"{device_prefix}:accounts_24h"
            )
            or 0,
            "failed_auths_1h": int(
                self.redis_client.get(f"{device_prefix}:failed_auths_1h")
                or 0
            ),
        }

        agent = {
            "reversals_24h": 0,
            "cashout_amount_1h": 0.0,
            "high_value_cashouts_1h": 0,
            "senders_24h": 0,
            "new_senders_7d": 0,
        }
        if agent_id:
            agent_prefix = self._key("agent", agent_id)
            agent = {
                "reversals_24h": int(
                    self.redis_client.get(
                        f"{agent_prefix}:reversals_24h"
                    )
                    or 0
                ),
                "cashout_amount_1h": float(
                    self.redis_client.get(
                        f"{agent_prefix}:cashout_amount_1h"
                    )
                    or 0
                ),
                "high_value_cashouts_1h": int(
                    self.redis_client.get(
                        f"{agent_prefix}:high_value_cashouts_1h"
                    )
                    or 0
                ),
                "senders_24h": self.redis_client.scard(
                    f"{agent_prefix}:senders_24h"
                )
                or 0,
                "new_senders_7d": int(
                    self.redis_client.get(
                        f"{agent_prefix}:new_senders_7d"
                    )
                    or 0
                ),
            }

        return {
            "sender": sender,
            "device": device,
            "agent": agent,
        }

    def process_transaction(self, payload, response):
        transaction_id = payload["transaction_id"]
        payload_hash = self._payload_hash(payload)
        key = self._idempotency_key(transaction_id)

        cached_value = self.redis_client.get(key)
        if cached_value:
            return self._handle_cached(cached_value, payload_hash)

        stored_value = json.dumps(
            {
                "payload_hash": payload_hash,
                "response": response,
            },
            separators=(",", ":"),
        )
        acquired = self.redis_client.set(
            key,
            stored_value,
            nx=True,
            ex=86400,
        )

        if not acquired:
            cached_value = self.redis_client.get(key)
            if cached_value:
                return self._handle_cached(cached_value, payload_hash)
            raise RuntimeError("Unable to reserve idempotence key")

        self._update_counters(payload)
        return False, response

    def _handle_cached(self, cached_value, payload_hash):
        cached_payload = json.loads(cached_value)
        if cached_payload.get("payload_hash") != payload_hash:
            raise IdempotencyConflict(
                "transaction_id already used with a different payload"
            )
        return True, cached_payload.get("response")

    def _update_counters(self, payload):
        sender_id = payload["sender_id"]
        receiver_id = payload.get("receiver_id")
        agent_id = payload.get("agent_id")
        operation_type = payload["operation_type"]
        amount = float(payload["amount"])

        pipeline = self.redis_client.pipeline(transaction=True)

        sender_prefix = self._key("user", sender_id)
        pipeline.incr(f"{sender_prefix}:txn_count_1h")
        pipeline.expire(f"{sender_prefix}:txn_count_1h", 3600, nx=True)

        pipeline.incrbyfloat(f"{sender_prefix}:txn_amount_1h", amount)
        pipeline.expire(f"{sender_prefix}:txn_amount_1h", 3600, nx=True)

        pipeline.sadd(
            self._key("device", payload["device_id"], "accounts_24h"),
            sender_id,
        )
        pipeline.expire(
            self._key("device", payload["device_id"], "accounts_24h"),
            86400,
            nx=True,
        )

        if operation_type == "PAYIN":
            last_payin_key = f"{sender_prefix}:last_payin"
            pipeline.hset(
                last_payin_key,
                mapping={
                    "amount": str(amount),
                    "occurred_at": payload.get("occurred_at")
                    or datetime.now(timezone.utc).isoformat(),
                },
            )
            pipeline.expire(last_payin_key, 3600, nx=True)

        if agent_id:
            agent_prefix = self._key("agent", agent_id)
            pipeline.incr(f"{agent_prefix}:reversals_24h")
            pipeline.expire(
                f"{agent_prefix}:reversals_24h",
                86400,
                nx=True,
            )

            if operation_type == "CASHOUT":
                pipeline.incrbyfloat(
                    f"{agent_prefix}:cashout_amount_1h",
                    amount,
                )
                pipeline.expire(
                    f"{agent_prefix}:cashout_amount_1h",
                    3600,
                    nx=True,
                )
                pipeline.incr(f"{agent_prefix}:high_value_cashouts_1h")
                pipeline.expire(
                    f"{agent_prefix}:high_value_cashouts_1h",
                    3600,
                    nx=True,
                )

        pipeline.execute()

        # Conditional set-based counters require inspecting SADD's return value.
        if receiver_id:
            if self._add_to_set(
                f"{sender_prefix}:beneficiaries_7d",
                receiver_id,
                604800,
            ):
                self._increment_counter(
                    f"{sender_prefix}:new_beneficiaries_24h",
                    86400,
                )

        if agent_id:
            agent_prefix = self._key("agent", agent_id)
            if self._add_to_set(
                f"{agent_prefix}:senders_24h",
                sender_id,
                86400,
            ):
                pass
            if self._add_to_set(
                f"{agent_prefix}:known_senders_7d",
                sender_id,
                604800,
            ):
                self._increment_counter(
                    f"{agent_prefix}:new_senders_7d",
                    604800,
                )

    def _add_to_set(self, key, member, ttl):
        added = self.redis_client.sadd(key, member)
        if added:
            self.redis_client.expire(key, ttl, nx=True)
        return bool(added)

    def _increment_counter(self, key, ttl):
        pipeline = self.redis_client.pipeline(transaction=True)
        pipeline.incr(key)
        pipeline.expire(key, ttl, nx=True)
        pipeline.execute()
