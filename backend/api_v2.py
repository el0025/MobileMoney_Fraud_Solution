"""B2B prediction blueprint backed by the shared v2 evaluation service."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from services.predict_evaluation import (
    AccountProfile,
    OperationType,
    PredictV2Request,
    PredictV2Service,
    StrictNumber,
)

__all__ = [
    "AccountProfile",
    "OperationType",
    "PredictV2Request",
    "StrictNumber",
    "create_predict_v2_blueprint",
]


def create_predict_v2_blueprint(
    require_api_key,
    redis_service,
    db,
    evaluation_model,
):
    blueprint = Blueprint("predict_v2", __name__)
    service = PredictV2Service(redis_service, db, evaluation_model)

    @blueprint.route("/v2/predict", methods=["POST"])
    @blueprint.route("/predict", methods=["POST"])
    @require_api_key
    def predict_v2():
        body = request.get_json(silent=True)
        tenant_id = getattr(request, "tenant_id", "default")
        response, status_code = service.evaluate(body, tenant_id)
        return jsonify(response), status_code

    return blueprint
