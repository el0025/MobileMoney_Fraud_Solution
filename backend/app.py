from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from flask_cors import CORS
import os
import logging
import json
import csv
import io
import hashlib
import secrets
import uuid
from pathlib import Path
import datetime
from flask_socketio import SocketIO
from flask import Flask, request, jsonify, send_file
from api_v2 import create_predict_v2_blueprint
from services.redis_velocity import RedisVelocityService
from services.predict_evaluation import PredictV2Service
import bcrypt
from dotenv import load_dotenv
load_dotenv()
from functools import wraps
import jwt
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

BASE_DIR = str(Path(__file__).resolve().parent)
JWT_SECRET = os.getenv("JWT_SECRET")

if not JWT_SECRET:
    raise Exception("JWT_SECRET manquant dans .env")

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"

def require_token(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization")

        if not auth_header or not auth_header.startswith("Bearer "):
            return jsonify({"error": "Token manquant"}), 401

        token = auth_header.split(" ")[1].strip()

        if not token:
            return jsonify({"error": "Token vide"}), 401

        if is_token_blacklisted(token):
            return jsonify({"error": "Token révoqué"}), 401

        try:
            decoded = jwt.decode(
                token,
                JWT_SECRET,
                algorithms=["HS256"]
            )

            if decoded.get("type") != "access":
                return jsonify({"error": "Token invalide"}), 401

            user_record = None
            if decoded.get("sub"):
                try:
                    user_record = db.session.get(User, int(decoded["sub"]))
                except (TypeError, ValueError):
                    user_record = None
            if user_record is None:
                user_record = User.query.filter_by(
                    email=decoded.get("email")
                ).first()
            if user_record is None or not user_record.is_active:
                return jsonify({"error": "Token invalide"}), 401
            if int(decoded.get("token_version", 0) or 0) != int(
                user_record.token_version or 0
            ):
                return jsonify({"error": "Token invalide"}), 401

            decoded["role"] = user_record.role
            decoded["tenant_id"] = user_record.tenant_id
            decoded["must_change_password"] = bool(
                user_record.must_change_password
            )

            if decoded.get("must_change_password") and request.endpoint not in {
                "change_password",
                "logout",
            }:
                return jsonify(
                    {"error": "Changement de mot de passe requis"}
                ), 403

            request.user = decoded

        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expiré"}), 401

        except jwt.InvalidTokenError:
            return jsonify({"error": "Token invalide"}), 401

        return f(*args, **kwargs)

    return wrapper
def require_admin(f):
    @wraps(f)
    def wrapper(*args, **kwargs):

        if not hasattr(request, "user"):
            return jsonify({"error": "Non authentifié"}), 401

        if request.user.get("role", "") != "admin":
            return jsonify({"error": "Accès refusé"}), 403

        return f(*args, **kwargs)

    return wrapper

def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _pseudonymize_email(email):
    if not email:
        return "unknown"
    return hashlib.sha256(email.encode("utf-8")).hexdigest()[:12]


def _password_strength_error(password):
    if not isinstance(password, str) or len(password) < 12:
        return "Le mot de passe doit contenir au moins 12 caractères"
    checks = (
        (any(char.isupper() for char in password), "une majuscule"),
        (any(char.islower() for char in password), "une minuscule"),
        (any(char.isdigit() for char in password), "un chiffre"),
        (any(not char.isalnum() for char in password), "un caractère spécial"),
    )
    missing = [label for ok, label in checks if not ok]
    if missing:
        return "Le mot de passe doit contenir " + ", ".join(missing)
    return None


def _build_user_tokens(user_record):
    now = datetime.datetime.now(datetime.UTC)
    common = {
        "sub": str(user_record.id),
        "email": user_record.email,
        "role": user_record.role,
        "tenant_id": user_record.tenant_id,
        "must_change_password": bool(
            getattr(user_record, "must_change_password", False)
        ),
        "token_version": int(getattr(user_record, "token_version", 0) or 0),
    }
    access_token = jwt.encode(
        {
            **common,
            "type": "access",
            "jti": str(uuid.uuid4()),
            "exp": now + datetime.timedelta(minutes=15),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    refresh_token = jwt.encode(
        {
            **common,
            "type": "refresh",
            "jti": str(uuid.uuid4()),
            "exp": now + datetime.timedelta(days=7),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    return access_token, refresh_token


def _set_refresh_cookie(response, refresh_token):
    response.set_cookie(
        "refresh_token",
        refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="Lax",
        max_age=7 * 24 * 3600,
        path="/",
    )
    return response


def is_token_blacklisted(token):
    token_hash = _hash_token(token)
    return (
        db.session.query(RevokedToken.id)
        .filter_by(token_hash=token_hash)
        .first()
        is not None
    )


def blacklist_token(token, reason="logout"):
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        claims = {}

    expires_at = claims.get("exp")
    if expires_at:
        expires_at = datetime.datetime.fromtimestamp(
            int(expires_at),
            datetime.UTC,
        )
    else:
        expires_at = datetime.datetime.now(datetime.UTC) + datetime.timedelta(
            days=7
        )

    revoked = RevokedToken(
        jti=claims.get("jti"),
        token_hash=_hash_token(token),
        token_type=claims.get("type", "access"),
        expires_at=expires_at,
        reason=reason,
    )
    db.session.add(revoked)
    db.session.commit()


API_KEY = os.getenv("API_KEY")
if not API_KEY:
    raise Exception("API_KEY manquante dans .env")

tenant_api_keys = {}
try:
    tenant_api_keys = json.loads(os.getenv("TENANT_API_KEYS", "{}") or "{}")
except json.JSONDecodeError:
    raise Exception("TENANT_API_KEYS doit être un objet JSON valide")
tenant_api_keys.setdefault(API_KEY, "default")


from functools import wraps

def require_api_key(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        key = request.headers.get("x-api-key", "").strip()

        if not key:
            return jsonify({"error": "API key manquante"}), 401

        tenant_id = tenant_api_keys.get(key)
        if not tenant_id:
            tenant_id = lookup_api_key_tenant(key)
        if not tenant_id:
            return jsonify({"error": "API key invalide"}), 401

        request.tenant_id = tenant_id

        return f(*args, **kwargs)

    return wrapper


# Configuration de l'application

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise Exception("DATABASE_URL manquant dans .env")
app = Flask(__name__)
redis_velocity_service = RedisVelocityService()


limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"],
    storage_uri=os.getenv("REDIS_URL") or "memory://"
)

FRONTEND_URL = os.getenv("FRONTEND_URL")

if not FRONTEND_URL:
    raise Exception("FRONTEND_URL manquant dans .env")

CORS(
    app,
    resources={
        r"/*": {
            "origins": [FRONTEND_URL],
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE"],
            "allow_headers": ["Content-Type", "Authorization", "x-api-key"]
        }
    },
    supports_credentials=True,
)

socketio = SocketIO(
    app,
    cors_allowed_origins=[FRONTEND_URL]
)

app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}
db = SQLAlchemy(app)


class FraudEvaluationV2(db.Model):
    __tablename__ = "fraud_evaluations_v2"
    __table_args__ = (
        db.UniqueConstraint(
            "tenant_id",
            "transaction_id",
            name="uq_tenant_transaction",
        ),
        db.Index("ix_fraud_evals_tenant_created", "tenant_id", "created_at"),
        db.Index(
            "ix_fraud_evals_review_queue",
            "tenant_id",
            "decision",
            "analyst_verdict",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(
        db.String(64),
        nullable=False,
        default="default",
        index=True,
    )
    transaction_id = db.Column(db.String(128), nullable=False)
    operation_type = db.Column(db.String(32), nullable=False)
    sender_id = db.Column(db.String(128), nullable=False)
    receiver_id = db.Column(db.String(128), nullable=True)
    agent_id = db.Column(db.String(128), nullable=True)
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), nullable=False)
    balance_before = db.Column(db.Float, nullable=False)
    sim_age_hours = db.Column(db.Integer, nullable=False)
    device_id = db.Column(db.String(128), nullable=False)
    account_profile = db.Column(db.String(32), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    risk_level = db.Column(db.String(16), nullable=False)
    decision = db.Column(db.String(16), nullable=False)
    recommended_action = db.Column(db.String(16), nullable=False)
    reasons = db.Column(db.JSON, nullable=False)
    detectors = db.Column(db.JSON, nullable=False)
    analyst_verdict = db.Column(db.String(32), nullable=True)
    created_at = db.Column(
        db.DateTime,
        default=db.func.current_timestamp(),
        nullable=False,
        index=True,
    )


class Tenant(db.Model):
    __tablename__ = "tenants"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime,
        default=db.func.current_timestamp(),
        nullable=False,
    )


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(
        db.Integer,
        db.ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    must_change_password = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )
    token_version = db.Column(db.Integer, nullable=False, default=0)
    role = db.Column(db.String(32), nullable=False, default="user")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime,
        default=db.func.current_timestamp(),
        nullable=False,
    )
    last_login_at = db.Column(db.DateTime, nullable=True)


class ApiKey(db.Model):
    __tablename__ = "api_keys"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(
        db.Integer,
        db.ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )
    key_prefix = db.Column(
        db.String(16),
        unique=True,
        nullable=False,
        index=True,
    )
    key_hash = db.Column(db.String(128), unique=True, nullable=False)
    label = db.Column(db.String(120), nullable=False, default="default")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime,
        default=db.func.current_timestamp(),
        nullable=False,
    )
    last_used_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)


class RevokedToken(db.Model):
    __tablename__ = "revoked_tokens"

    id = db.Column(db.Integer, primary_key=True)
    jti = db.Column(db.String(64), unique=True, nullable=True, index=True)
    token_hash = db.Column(
        db.String(64),
        unique=True,
        nullable=False,
        index=True,
    )
    token_type = db.Column(db.String(16), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(
        db.DateTime,
        default=db.func.current_timestamp(),
        nullable=False,
    )
    reason = db.Column(db.String(120), nullable=True)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, nullable=True, index=True)
    actor_id = db.Column(db.Integer, nullable=True, index=True)
    action = db.Column(db.String(120), nullable=False, index=True)
    resource_type = db.Column(db.String(80), nullable=True)
    resource_id = db.Column(db.String(128), nullable=True)
    metadata_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(
        db.DateTime,
        default=db.func.current_timestamp(),
        nullable=False,
        index=True,
    )


def ensure_default_tenant():
    tenant = Tenant.query.filter_by(slug="default").first()
    if tenant is None:
        tenant = Tenant(slug="default", name="Tenant par défaut")
        db.session.add(tenant)
        db.session.commit()
    return tenant


def audit_event(action, tenant_id=None, actor_id=None,
                resource_type=None, resource_id=None, metadata=None):
    db.session.add(
        AuditLog(
            tenant_id=tenant_id,
            actor_id=actor_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_json=metadata,
        )
    )
    db.session.commit()


def _user_tenant_slug(user_claims):
    tenant_id = user_claims.get("tenant_id")
    if tenant_id is None:
        return "default"
    try:
        tenant = db.session.get(Tenant, int(tenant_id))
    except (TypeError, ValueError):
        return "default"
    return tenant.slug if tenant else "default"


def _user_tenant_id(user_claims):
    tenant_id = user_claims.get("tenant_id")
    if tenant_id is not None:
        try:
            return int(tenant_id)
        except (TypeError, ValueError):
            pass
    tenant = Tenant.query.filter_by(slug="default").first()
    return tenant.id if tenant else None


def _actor_id(user_claims):
    try:
        return int(user_claims.get("sub"))
    except (TypeError, ValueError):
        return None


def _user_public(user):
    return {
        "id": user.id,
        "tenant_id": user.tenant_id,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "must_change_password": bool(user.must_change_password),
        "created_at": user.created_at,
        "last_login_at": user.last_login_at,
    }


def _api_key_public(api_key):
    return {
        "id": api_key.id,
        "tenant_id": api_key.tenant_id,
        "key_prefix": api_key.key_prefix,
        "label": api_key.label,
        "is_active": api_key.is_active,
        "created_at": api_key.created_at,
        "last_used_at": api_key.last_used_at,
        "revoked_at": api_key.revoked_at,
    }


_api_key_tenant_cache = {}


def _hash_api_key(key):
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def sync_api_keys_from_env():
    for raw_key, tenant_slug in tenant_api_keys.items():
        tenant = Tenant.query.filter_by(slug=tenant_slug).first()
        if tenant is None:
            tenant = Tenant(slug=tenant_slug, name=tenant_slug)
            db.session.add(tenant)
            db.session.commit()

        key_hash = _hash_api_key(raw_key)
        existing = ApiKey.query.filter_by(key_hash=key_hash).first()
        if existing is None:
            db.session.add(
                ApiKey(
                    tenant_id=tenant.id,
                    key_prefix=raw_key[:12],
                    key_hash=key_hash,
                    label="environment",
                )
            )

    db.session.commit()


def lookup_api_key_tenant(key):
    cached = _api_key_tenant_cache.get(key)
    if cached:
        return cached

    api_key = ApiKey.query.filter_by(
        key_hash=_hash_api_key(key),
        is_active=True,
    ).first()
    if api_key is None:
        return None

    tenant = db.session.get(Tenant, api_key.tenant_id)
    tenant_slug = tenant.slug if tenant else "default"
    api_key.last_used_at = datetime.datetime.now(datetime.UTC)
    db.session.commit()
    _api_key_tenant_cache[key] = tenant_slug
    return tenant_slug


@app.route('/v2/transactions/<transaction_id>/review', methods=['PATCH'])
@require_token
@require_admin
def review_v2_transaction(transaction_id):
    data = request.get_json(silent=True) or {}
    analyst_verdict = data.get("analyst_verdict")
    if analyst_verdict not in {"CONFIRMED_FRAUD", "FALSE_POSITIVE"}:
        return jsonify(
            {
                "error": "analyst_verdict must be "
                "CONFIRMED_FRAUD or FALSE_POSITIVE"
            }
        ), 400

    tenant_slug = _user_tenant_slug(request.user)
    evaluation = FraudEvaluationV2.query.filter_by(
        tenant_id=tenant_slug,
        transaction_id=transaction_id,
    ).first()
    if evaluation is None:
        return jsonify({"error": "Transaction not found"}), 404

    evaluation.analyst_verdict = analyst_verdict
    db.session.commit()
    logging.info(
        "[REVIEW] transaction=%s verdict=%s reviewer=%s",
        transaction_id,
        analyst_verdict,
        request.user.get("sub") or _pseudonymize_email(request.user.get("email", "")),
    )
    audit_event(
        "transaction.reviewed",
        tenant_id=_user_tenant_id(request.user),
        actor_id=_actor_id(request.user),
        resource_type="transaction",
        resource_id=transaction_id,
        metadata={"analyst_verdict": analyst_verdict},
    )

    return jsonify(
        {
            "transaction_id": transaction_id,
            "analyst_verdict": analyst_verdict,
        }
    ), 200


@app.route('/v2/transactions/review-queue', methods=['GET'])
@require_token
@require_admin
def review_queue():
    tenant_slug = _user_tenant_slug(request.user)
    evaluations = FraudEvaluationV2.query.filter_by(
        tenant_id=tenant_slug,
        decision="REVIEW",
        analyst_verdict=None,
    ).order_by(FraudEvaluationV2.created_at.desc()).all()

    return jsonify(
        [
            {
                "transaction_id": evaluation.transaction_id,
                "operation_type": evaluation.operation_type,
                "sender_id": evaluation.sender_id,
                "amount": evaluation.amount,
                "currency": evaluation.currency,
                "score": evaluation.score,
                "risk_level": evaluation.risk_level,
                "reasons": evaluation.reasons,
            }
            for evaluation in evaluations
        ]
    ), 200


@app.route('/v2/transactions', methods=['GET'])
@require_token
@require_admin
def v2_transactions():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    decision = request.args.get("decision")
    risk_level = request.args.get("risk_level")
    analyst_verdict = request.args.get("analyst_verdict")

    page = max(1, page)
    per_page = min(max(1, per_page), 100)

    query = FraudEvaluationV2.query.filter_by(
        tenant_id=_user_tenant_slug(request.user)
    )
    if decision:
        query = query.filter_by(decision=decision)
    if risk_level:
        query = query.filter_by(risk_level=risk_level)
    if analyst_verdict:
        query = query.filter_by(analyst_verdict=analyst_verdict)

    total = query.count()
    evaluations = (
        query.order_by(FraudEvaluationV2.created_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
        .items
    )

    return jsonify(
        {
            "transactions": [
                {
                    "id": evaluation.id,
                    "transaction_id": evaluation.transaction_id,
                    "operation_type": evaluation.operation_type,
                    "sender_id": evaluation.sender_id,
                    "receiver_id": evaluation.receiver_id,
                    "agent_id": evaluation.agent_id,
                    "amount": evaluation.amount,
                    "currency": evaluation.currency,
                    "balance_before": evaluation.balance_before,
                    "sim_age_hours": evaluation.sim_age_hours,
                    "device_id": evaluation.device_id,
                    "account_profile": evaluation.account_profile,
                    "score": evaluation.score,
                    "risk_level": evaluation.risk_level,
                    "decision": evaluation.decision,
                    "recommended_action": evaluation.recommended_action,
                    "analyst_verdict": evaluation.analyst_verdict,
                    "created_at": evaluation.created_at,
                }
                for evaluation in evaluations
            ],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
            },
        }
    ), 200


@app.route('/v2/metrics', methods=['GET'])
@require_token
@require_admin
def v2_metrics():
    tenant_filter = {"tenant_id": _user_tenant_slug(request.user)}
    total = FraudEvaluationV2.query.filter_by(**tenant_filter).count()
    decisions = dict(
        FraudEvaluationV2.query.filter_by(**tenant_filter).with_entities(
            FraudEvaluationV2.decision,
            db.func.count(FraudEvaluationV2.id),
        )
        .group_by(FraudEvaluationV2.decision)
        .all()
    )
    risk_levels = dict(
        FraudEvaluationV2.query.filter_by(**tenant_filter).with_entities(
            FraudEvaluationV2.risk_level,
            db.func.count(FraudEvaluationV2.id),
        )
        .group_by(FraudEvaluationV2.risk_level)
        .all()
    )
    verdicts = dict(
        FraudEvaluationV2.query.filter_by(**tenant_filter).with_entities(
            FraudEvaluationV2.analyst_verdict,
            db.func.count(FraudEvaluationV2.id),
        )
        .group_by(FraudEvaluationV2.analyst_verdict)
        .all()
    )

    return jsonify(
        {
            "total": total,
            "decisions": decisions,
            "risk_levels": risk_levels,
            "analyst_verdicts": verdicts,
        }
    ), 200


@app.route('/v2/transactions/export', methods=['GET'])
@require_token
@require_admin
def v2_transactions_export():
    evaluations = FraudEvaluationV2.query.filter_by(
        tenant_id=_user_tenant_slug(request.user)
    ).order_by(
        FraudEvaluationV2.created_at.desc()
    ).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "transaction_id",
            "operation_type",
            "sender_id",
            "receiver_id",
            "agent_id",
            "amount",
            "currency",
            "balance_before",
            "sim_age_hours",
            "device_id",
            "account_profile",
            "score",
            "risk_level",
            "decision",
            "recommended_action",
            "analyst_verdict",
            "created_at",
        ]
    )
    for evaluation in evaluations:
        writer.writerow(
            [
                evaluation.transaction_id,
                evaluation.operation_type,
                evaluation.sender_id,
                evaluation.receiver_id,
                evaluation.agent_id,
                evaluation.amount,
                evaluation.currency,
                evaluation.balance_before,
                evaluation.sim_age_hours,
                evaluation.device_id,
                evaluation.account_profile,
                evaluation.score,
                evaluation.risk_level,
                evaluation.decision,
                evaluation.recommended_action,
                evaluation.analyst_verdict,
                evaluation.created_at,
            ]
        )

    payload = io.BytesIO(output.getvalue().encode("utf-8"))
    return send_file(
        payload,
        mimetype="text/csv",
        as_attachment=True,
        download_name="fraud_evaluations_v2.csv",
    )


@app.route('/v2/audit-logs', methods=['GET'])
@require_token
@require_admin
def v2_audit_logs():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 50, type=int)
    page = max(1, page)
    per_page = min(max(1, per_page), 200)

    tenant_id = _user_tenant_id(request.user)
    query = AuditLog.query.filter_by(tenant_id=tenant_id)
    total = query.count()
    entries = (
        query.order_by(AuditLog.created_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
        .items
    )
    return jsonify(
        {
            "logs": [
                {
                    "id": entry.id,
                    "tenant_id": entry.tenant_id,
                    "actor_id": entry.actor_id,
                    "action": entry.action,
                    "resource_type": entry.resource_type,
                    "resource_id": entry.resource_id,
                    "metadata": entry.metadata_json,
                    "created_at": entry.created_at,
                }
                for entry in entries
            ],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
            },
        }
    ), 200


@app.route('/v2/users', methods=['GET'])
@require_token
@require_admin
def v2_users():
    tenant_id = _user_tenant_id(request.user)
    users = User.query.filter_by(tenant_id=tenant_id).order_by(
        User.email.asc()
    ).all()
    return jsonify([_user_public(user) for user in users]), 200


@app.route('/v2/users/<int:user_id>', methods=['PATCH'])
@require_token
@require_admin
def update_user(user_id):
    data = request.get_json(silent=True) or {}
    tenant_id = _user_tenant_id(request.user)
    user = User.query.filter_by(id=user_id, tenant_id=tenant_id).first()
    if user is None:
        return jsonify({"error": "Utilisateur introuvable"}), 404

    new_role = data.get("role")
    new_is_active = data.get("is_active")
    if new_role is not None and new_role not in {"admin", "user"}:
        return jsonify({"error": "role invalide"}), 400
    if new_is_active is not None and not isinstance(new_is_active, bool):
        return jsonify({"error": "is_active doit être un booléen"}), 400

    actor_id = _actor_id(request.user)
    if user.id == actor_id:
        if new_role is not None and new_role != user.role:
            return jsonify(
                {"error": "Impossible de modifier son propre rôle"}
            ), 400
        if new_is_active is False:
            return jsonify(
                {"error": "Impossible de désactiver son propre compte"}
            ), 400

    removes_active_admin = (
        user.role == "admin"
        and user.is_active
        and (
            (new_role is not None and new_role != "admin")
            or new_is_active is False
        )
    )
    if removes_active_admin:
        other_admins = User.query.filter(
            User.tenant_id == tenant_id,
            User.role == "admin",
            User.is_active.is_(True),
            User.id != user.id,
        ).count()
        if other_admins == 0:
            return jsonify(
                {"error": "Le tenant doit conserver au moins un admin actif"}
            ), 400

    changed = {}
    if new_role is not None and new_role != user.role:
        user.role = new_role
        changed["role"] = new_role
    if new_is_active is not None and new_is_active != user.is_active:
        user.is_active = new_is_active
        changed["is_active"] = new_is_active
        if new_is_active is False:
            user.token_version = int(user.token_version or 0) + 1

    if changed:
        db.session.commit()
        audit_event(
            "user.updated",
            tenant_id=tenant_id,
            actor_id=actor_id,
            resource_type="user",
            resource_id=str(user.id),
            metadata=changed,
        )

    return jsonify(_user_public(user)), 200


@app.route('/v2/users/<int:user_id>/reset-password', methods=['POST'])
@require_token
@require_admin
def reset_user_password(user_id):
    tenant_id = _user_tenant_id(request.user)
    user = User.query.filter_by(id=user_id, tenant_id=tenant_id).first()
    if user is None:
        return jsonify({"error": "Utilisateur introuvable"}), 404

    temporary_password = secrets.token_urlsafe(18) + "Aa1!"
    user.password_hash = bcrypt.hashpw(
        temporary_password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")
    user.must_change_password = True
    user.token_version = int(user.token_version or 0) + 1
    db.session.commit()
    audit_event(
        "user.password_reset",
        tenant_id=tenant_id,
        actor_id=_actor_id(request.user),
        resource_type="user",
        resource_id=str(user.id),
        metadata={"must_change_password": True},
    )
    return jsonify(
        {
            "user": _user_public(user),
            "temporary_password": temporary_password,
            "must_change_password": True,
        }
    ), 200


@app.route('/v2/api-keys', methods=['GET'])
@require_token
@require_admin
def list_api_keys():
    tenant_id = _user_tenant_id(request.user)
    keys = ApiKey.query.filter_by(tenant_id=tenant_id).order_by(
        ApiKey.created_at.desc()
    ).all()
    return jsonify([_api_key_public(api_key) for api_key in keys]), 200


@app.route('/v2/api-keys', methods=['POST'])
@require_token
@require_admin
def create_api_key():
    data = request.get_json(silent=True) or {}
    label = str(data.get("label") or "default").strip()[:120] or "default"
    tenant_id = _user_tenant_id(request.user)

    raw_key = None
    for _ in range(5):
        candidate = "sk_" + secrets.token_urlsafe(24)
        if ApiKey.query.filter_by(key_prefix=candidate[:16]).first() is None:
            raw_key = candidate
            break
    if raw_key is None:
        return jsonify({"error": "Impossible de générer une clé unique"}), 500

    api_key = ApiKey(
        tenant_id=tenant_id,
        key_prefix=raw_key[:16],
        key_hash=_hash_api_key(raw_key),
        label=label,
        is_active=True,
    )
    db.session.add(api_key)
    db.session.commit()
    _api_key_tenant_cache.clear()
    audit_event(
        "api_key.created",
        tenant_id=tenant_id,
        actor_id=_actor_id(request.user),
        resource_type="api_key",
        resource_id=str(api_key.id),
        metadata={"label": label, "key_prefix": api_key.key_prefix},
    )
    payload = _api_key_public(api_key)
    payload["api_key"] = raw_key
    return jsonify(payload), 201


@app.route('/v2/api-keys/<int:key_id>/revoke', methods=['POST'])
@require_token
@require_admin
def revoke_api_key(key_id):
    tenant_id = _user_tenant_id(request.user)
    api_key = ApiKey.query.filter_by(id=key_id, tenant_id=tenant_id).first()
    if api_key is None:
        return jsonify({"error": "Clé API introuvable"}), 404
    if api_key.is_active:
        api_key.is_active = False
        api_key.revoked_at = datetime.datetime.now(datetime.UTC)
        db.session.commit()
        _api_key_tenant_cache.clear()
        audit_event(
            "api_key.revoked",
            tenant_id=tenant_id,
            actor_id=_actor_id(request.user),
            resource_type="api_key",
            resource_id=str(api_key.id),
            metadata={
                "label": api_key.label,
                "key_prefix": api_key.key_prefix,
            },
        )
    return jsonify(_api_key_public(api_key)), 200


app.register_blueprint(
    create_predict_v2_blueprint(
        require_api_key,
        redis_velocity_service,
        db,
        FraudEvaluationV2,
    )
)

predict_v2_service = PredictV2Service(
    redis_velocity_service,
    db,
    FraudEvaluationV2,
)


@app.route('/v2/cockpit/predict', methods=['POST'])
@require_token
def cockpit_predict_v2():
    body = request.get_json(silent=True)
    tenant_id = _user_tenant_slug(request.user)
    response, status_code = predict_v2_service.evaluate(body, tenant_id)
    return jsonify(response), status_code

def init_db():
    with app.app_context():
        db.create_all()
        ensure_default_tenant()
        sync_api_keys_from_env()


@app.route('/')
def home():
    return jsonify({"message": "API de détection de fraude v2"}), 200


@app.route('/openapi.json')
def openapi_specification():
    openapi_path = os.path.join(
        os.path.dirname(BASE_DIR),
        "docs",
        "openapi.json",
    )
    with open(openapi_path, "r", encoding="utf-8") as openapi_file:
        return jsonify(json.load(openapi_file))


@app.route('/system/health')
@limiter.exempt
def system_health():
    database_ok = True
    redis_ok = True

    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        database_ok = False

    try:
        redis_ok = bool(redis_velocity_service.redis_client.ping())
    except Exception:
        redis_ok = False

    status = "OK" if database_ok and redis_ok else "DEGRADED"
    return jsonify(
        {
            "status": status,
            "components": {
                "api": "UP",
                "database": "UP" if database_ok else "DOWN",
                "redis": "UP" if redis_ok else "DOWN",
            },
        }
    ), (200 if status == "OK" else 503)


@app.route('/v2/users', methods=['POST'])
@app.route('/register', methods=['POST'])
@limiter.limit("5 per minute")
@require_token
@require_admin
def register():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password")
    role = data.get("role", "user")

    if not email:
        return jsonify({"error": "Email requis"}), 400
    if role not in {"admin", "user"}:
        return jsonify({"error": "role invalide"}), 400

    generated_password = None
    if not password:
        password = secrets.token_urlsafe(18) + "Aa1!"
        generated_password = password
    else:
        strength_error = _password_strength_error(password)
        if strength_error:
            return jsonify({"error": strength_error}), 400

    hashed_pw = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")

    try:
        tenant_id = _user_tenant_id(request.user)
        if tenant_id is None:
            tenant_id = ensure_default_tenant().id
        user = User(
            tenant_id=tenant_id,
            email=email,
            password_hash=hashed_pw,
            role=role,
            must_change_password=True,
        )
        db.session.add(user)
        db.session.commit()
        audit_event(
            "user.created",
            tenant_id=tenant_id,
            actor_id=_actor_id(request.user),
            resource_type="user",
            resource_id=str(user.id),
            metadata={"role": role},
        )

        response = {
            "message": "Utilisateur créé",
            "email": email,
            "role": role,
            "must_change_password": True,
            "user": _user_public(user),
        }
        if generated_password:
            response["temporary_password"] = generated_password
        return jsonify(response), 201

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Email déjà utilisé"}), 400
    

@app.route('/login', methods=['POST'])
@limiter.limit("5 per minute")
def login():
    data = request.json

    email = data.get("email", "").strip().lower()
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Email et password requis"}), 400

    user_record = User.query.filter_by(email=email, is_active=True).first()

    if user_record:
        stored_password = user_record.password_hash
        role = user_record.role

        if bcrypt.checkpw(password.encode(), stored_password.encode("utf-8")):

            now = datetime.datetime.now(datetime.UTC)
            user_record.last_login_at = now
            db.session.commit()

            access_token, refresh_token = _build_user_tokens(user_record)
            must_change_password = bool(user_record.must_change_password)

            response = jsonify({
                "message": "Login réussi",
                "access_token": access_token,
                "must_change_password": must_change_password,
                "user": {
                    "email": email,
                    "role": role,
                    "must_change_password": must_change_password,
                },
            })
            response = _set_refresh_cookie(response, refresh_token)
            return response, 200

    logging.warning("[LOGIN FAILED] user=%s", _pseudonymize_email(email))

    return jsonify({"error": "Email ou mot de passe incorrect"}), 401

@app.route('/v2/auth/change-password', methods=['POST'])
@require_token
def change_password():
    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password")
    new_password = data.get("new_password")

    if not current_password or not new_password:
        return jsonify(
            {"error": "current_password et new_password requis"}
        ), 400

    strength_error = _password_strength_error(new_password)
    if strength_error:
        return jsonify({"error": strength_error}), 400

    if current_password == new_password:
        return jsonify(
            {"error": "Le nouveau mot de passe doit être différent"}
        ), 400

    user_record = None
    if request.user.get("sub"):
        try:
            user_record = db.session.get(User, int(request.user["sub"]))
        except (TypeError, ValueError):
            user_record = None
    if user_record is None:
        user_record = User.query.filter_by(
            email=request.user.get("email")
        ).first()

    if user_record is None or not user_record.is_active:
        return jsonify({"error": "Utilisateur introuvable"}), 404

    if not bcrypt.checkpw(
        current_password.encode("utf-8"),
        user_record.password_hash.encode("utf-8"),
    ):
        return jsonify({"error": "Mot de passe actuel incorrect"}), 401

    user_record.password_hash = bcrypt.hashpw(
        new_password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")
    user_record.must_change_password = False
    user_record.token_version = int(user_record.token_version or 0) + 1
    db.session.commit()

    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        old_token = auth_header.split(" ", 1)[1].strip()
        if old_token:
            blacklist_token(old_token, reason="password_change")
    old_refresh = request.cookies.get("refresh_token")
    if old_refresh:
        blacklist_token(old_refresh, reason="password_change")

    audit_event(
        "user.password_changed",
        tenant_id=user_record.tenant_id,
        actor_id=user_record.id,
        resource_type="user",
        resource_id=str(user_record.id),
    )

    access_token, refresh_token = _build_user_tokens(user_record)
    response = jsonify(
        {
            "message": "Mot de passe modifié",
            "access_token": access_token,
            "must_change_password": False,
            "user": {
                "email": user_record.email,
                "role": user_record.role,
                "must_change_password": False,
            },
        }
    )
    response = _set_refresh_cookie(response, refresh_token)
    logging.info(
        "[SECURITY] Password changed for user_id=%s",
        user_record.id,
    )
    return response, 200


@app.route('/logout', methods=['POST'])
@require_token
def logout():
    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return jsonify({"error": "Token invalide"}), 401

    token = auth_header.split(" ")[1].strip()

    if not token:
        return jsonify({"error": "Token vide"}), 401

    blacklist_token(token)

    logging.info("[SECURITY] Access token blacklisted")

    response = jsonify({"message": "Déconnecté"})
    response.set_cookie(
        "refresh_token",
        "",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="Lax",
        expires=0,
        path="/",
    )
    return response, 200

@app.route('/refresh', methods=['POST'])
@limiter.limit("10 per minute")
def refresh():
    data = request.get_json(silent=True) or {}
    token = request.cookies.get("refresh_token") or data.get("refresh_token")

    if not token:
        return jsonify({"error": "Refresh token manquant"}), 400

    if is_token_blacklisted(token):
        return jsonify({"error": "Refresh token révoqué"}), 401

    try:
        decoded = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])

        if decoded.get("type") != "refresh":
            return jsonify({"error": "Token invalide"}), 401

        user_record = None
        if decoded.get("sub"):
            try:
                user_record = db.session.get(User, int(decoded["sub"]))
            except (TypeError, ValueError):
                user_record = None
        if user_record is None:
            user_record = User.query.filter_by(
                email=decoded.get("email")
            ).first()

        if user_record is not None and user_record.is_active:
            new_access, new_refresh = _build_user_tokens(user_record)
            must_change_password = bool(user_record.must_change_password)
        else:
            now = datetime.datetime.now(datetime.UTC)
            common = {
                "email": decoded["email"],
                "role": decoded.get("role", "user"),
                "tenant_id": decoded.get("tenant_id"),
                "must_change_password": bool(
                    decoded.get("must_change_password", False)
                ),
            }
            if decoded.get("sub"):
                common["sub"] = decoded["sub"]
            new_access = jwt.encode(
                {
                    **common,
                    "type": "access",
                    "jti": str(uuid.uuid4()),
                    "exp": now + datetime.timedelta(minutes=15),
                },
                JWT_SECRET,
                algorithm="HS256",
            )
            new_refresh = jwt.encode(
                {
                    **common,
                    "type": "refresh",
                    "jti": str(uuid.uuid4()),
                    "exp": now + datetime.timedelta(days=7),
                },
                JWT_SECRET,
                algorithm="HS256",
            )
            must_change_password = common["must_change_password"]

        blacklist_token(token)
        response = jsonify(
            {
                "access_token": new_access,
                "must_change_password": must_change_password,
            }
        )
        response = _set_refresh_cookie(response, new_refresh)
        return response, 200

    except jwt.ExpiredSignatureError:
        return jsonify({"error": "Refresh token expiré"}), 401

    except jwt.InvalidTokenError:
        return jsonify({"error": "Refresh token invalide"}), 401
# Lancer l'application
if __name__ == '__main__':
     init_db()
     with app.app_context():
        db.create_all()  # Création des tables
        logging.info("Tables de la base de données créées.")

     socketio.run(
         app,
         debug=False,
         host='0.0.0.0',
         port=5000,
         allow_unsafe_werkzeug=True,
     )
