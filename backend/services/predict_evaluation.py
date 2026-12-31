"""Shared v2 prediction pipeline used by the B2B and cockpit endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    ValidationError,
    field_validator,
    model_validator,
)

from services.fraud_detectors import (
    SUPPORTED_CURRENCIES,
    aggregate_decision,
    run_detectors,
)
from services.redis_velocity import IdempotencyConflict, RedisVelocityService


class OperationType(str, Enum):
    PAYIN = "PAYIN"
    P2P = "P2P"
    PAYOUT = "PAYOUT"
    CASHOUT = "CASHOUT"


class AccountProfile(str, Enum):
    PARTICULIER = "PARTICULIER"
    COMMERCANT = "COMMERCANT"
    AGENT = "AGENT"


StrictNumber = Union[StrictInt, StrictFloat]


class PredictV2Request(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    transaction_id: StrictStr = Field(min_length=1)
    sender_id: StrictStr = Field(min_length=1)
    operation_type: OperationType
    receiver_id: Optional[StrictStr] = None
    agent_id: Optional[StrictStr] = None
    amount: StrictNumber = Field(gt=0, allow_inf_nan=False)
    balance_before: StrictNumber = Field(ge=0, allow_inf_nan=False)
    sim_age_hours: StrictInt = Field(ge=0)
    device_id: StrictStr = Field(min_length=1)
    account_profile: AccountProfile
    is_new_beneficiary: StrictBool
    currency: StrictStr = Field(min_length=3, max_length=3)
    occurred_at: Optional[datetime] = None
    country: Optional[StrictStr] = None

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value):
        if not value.isalpha() or value != value.upper():
            raise ValueError("currency must be a 3-letter ISO 4217 code")
        if value not in SUPPORTED_CURRENCIES:
            raise ValueError("currency is not supported")
        return value

    @field_validator("country")
    @classmethod
    def validate_country(cls, value):
        if value is not None and (
            len(value) != 2 or not value.isalpha() or value != value.upper()
        ):
            raise ValueError("country must be a 2-letter ISO 3166-1 code")
        return value

    @model_validator(mode="after")
    def validate_conditional_fields(self):
        if self.operation_type in {OperationType.P2P, OperationType.PAYOUT}:
            if not self.receiver_id:
                raise ValueError(
                    "receiver_id is required for P2P and PAYOUT"
                )

        if self.operation_type in {OperationType.PAYOUT, OperationType.CASHOUT}:
            if not self.agent_id:
                raise ValueError(
                    "agent_id is required for PAYOUT and CASHOUT"
                )

        return self


class PredictV2Service:
    """Single source of truth for the v2 evaluation pipeline."""

    def __init__(self, redis_service, db, evaluation_model):
        self.redis_service = redis_service
        self.db = db
        self.evaluation_model = evaluation_model

    def evaluate(self, body, tenant_id="default"):
        if not isinstance(body, dict):
            return {"error": "JSON body required"}, 400

        try:
            validated = PredictV2Request.model_validate(body)
        except ValidationError as error:
            return (
                {
                    "error": "validation_failed",
                    "details": error.errors(
                        include_url=False,
                        include_context=False,
                        include_input=False,
                    ),
                },
                422,
            )

        payload = validated.model_dump(mode="json")
        tenant_redis_service = RedisVelocityService(
            redis_client=self.redis_service.redis_client,
            tenant_id=tenant_id,
        )
        snapshot = tenant_redis_service.get_velocity_snapshot(payload)
        detectors, reasons = run_detectors(payload, snapshot)
        decision = aggregate_decision(detectors, reasons)

        response = {
            "transaction_id": payload["transaction_id"],
            "score": decision["score"],
            "risk_level": decision["risk_level"],
            "decision": decision["decision"],
            "recommended_action": decision["recommended_action"],
            "reasons": reasons,
            "detectors": {
                name: {
                    "triggered": detector["triggered"],
                    "score": detector["score"],
                    "signals": detector["signals"],
                }
                for name, detector in detectors.items()
            },
            "generated_at": datetime.now(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z"),
            "schema_version": "2.0",
        }

        try:
            replayed, response = tenant_redis_service.process_transaction(
                payload,
                response,
            )
        except IdempotencyConflict:
            return (
                {
                    "error": "conflict",
                    "message": (
                        "transaction_id already used with a different payload"
                    ),
                },
                409,
            )

        if not replayed:
            evaluation = self.evaluation_model(
                tenant_id=tenant_id,
                transaction_id=payload["transaction_id"],
                operation_type=payload["operation_type"],
                sender_id=payload["sender_id"],
                receiver_id=payload.get("receiver_id"),
                agent_id=payload.get("agent_id"),
                amount=payload["amount"],
                currency=payload["currency"],
                balance_before=payload["balance_before"],
                sim_age_hours=payload["sim_age_hours"],
                device_id=payload["device_id"],
                account_profile=payload["account_profile"],
                score=response["score"],
                risk_level=response["risk_level"],
                decision=response["decision"],
                recommended_action=response["recommended_action"],
                reasons=response["reasons"],
                detectors=response["detectors"],
            )
            self.db.session.add(evaluation)
            self.db.session.commit()

        return response, 200
