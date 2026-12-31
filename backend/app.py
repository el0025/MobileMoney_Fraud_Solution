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
import base64
import hmac
import secrets
import struct
import time
import uuid
import urllib.request
from pathlib import Path
import datetime
from urllib.parse import quote, urlencode
from flask_socketio import SocketIO
from flask import Flask, request, jsonify, send_file, session, redirect
from api_v2 import create_predict_v2_blueprint
from services.redis_velocity import RedisVelocityService
from services.predict_evaluation import PredictV2Service
from services.pilot_quality import compute_pilot_quality
import bcrypt
from dotenv import load_dotenv
load_dotenv()
from functools import wraps
import jwt
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_swagger_ui import get_swaggerui_blueprint
from werkzeug.middleware.proxy_fix import ProxyFix
from services.observability import configure_logging, register_request_logging

BASE_DIR = str(Path(__file__).resolve().parent)


def _read_setting(name, default=None):
    file_path = os.getenv(f"{name}_FILE")
    if file_path:
        return Path(file_path).read_text(encoding="utf-8").strip()
    value = os.getenv(name)
    return default if value is None else value


JWT_SECRET = _read_setting("JWT_SECRET")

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


def _rate_limit_key():
    api_key = request.headers.get("x-api-key", "").strip()
    if api_key:
        metadata = _resolve_api_key(api_key)
        if metadata and not metadata.get("expired"):
            return "api:" + hashlib.sha256(api_key.encode("utf-8")).hexdigest()

    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        if token:
            return "jwt:" + hashlib.sha256(token.encode("utf-8")).hexdigest()

    return get_remote_address()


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


def _generate_totp_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _totp_code(secret, timestamp=None, step=30, digits=6):
    try:
        padded = secret + "=" * ((8 - len(secret) % 8) % 8)
        key = base64.b32decode(padded)
    except (TypeError, ValueError):
        return None
    counter = int((time.time() if timestamp is None else timestamp) // step)
    digest = hmac.new(
        key,
        struct.pack(">Q", counter),
        hashlib.sha1,
    ).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10 ** digits)).zfill(digits)


def _verify_totp(secret, code, window=1):
    if not secret or not code:
        return False
    normalized = str(code).strip()
    if len(normalized) != 6 or not normalized.isdigit():
        return False
    now = time.time()
    for offset in range(-window, window + 1):
        candidate = _totp_code(secret, now + offset * 30)
        if candidate and hmac.compare_digest(candidate, normalized):
            return True
    return False


def _totp_uri(secret, email, issuer="Fraude Mobile Money"):
    label = quote(f"{issuer}:{email}")
    return (
        f"otpauth://totp/{label}?secret={secret}"
        f"&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"
    )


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


API_KEY = _read_setting("API_KEY")
if not API_KEY:
    raise Exception("API_KEY manquante dans .env")

tenant_api_keys = {}
try:
    tenant_api_keys = json.loads(
        _read_setting("TENANT_API_KEYS", "{}") or "{}"
    )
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

        metadata = _resolve_api_key(key)
        if not metadata:
            return jsonify({"error": "API key invalide"}), 401
        if metadata.get("expired"):
            return jsonify({"error": "API key expirée"}), 401
        if "predict" not in metadata.get("scopes", set()):
            return jsonify({"error": "Scope API insuffisant"}), 403

        request.tenant_id = metadata["tenant_id"]
        api_key_id = metadata.get("api_key_id")
        if api_key_id is not None:
            db.session.query(ApiKey).filter_by(id=api_key_id).update(
                {
                    ApiKey.usage_count: (
                        db.func.coalesce(ApiKey.usage_count, 0) + 1
                    ),
                    ApiKey.last_used_at: _utcnow_naive(),
                },
                synchronize_session=False,
            )
            db.session.commit()

        return f(*args, **kwargs)

    return wrapper


# Configuration de l'application

configure_logging()

DATABASE_URL = _read_setting("DATABASE_URL")
if not DATABASE_URL:
    raise Exception("DATABASE_URL manquant dans .env")
app = Flask(__name__)
app.secret_key = JWT_SECRET
app.config["SESSION_COOKIE_SECURE"] = COOKIE_SECURE
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.wsgi_app = ProxyFix(
    app.wsgi_app,
    x_for=1,
    x_proto=1,
    x_host=1,
)
register_request_logging(app)
app.register_blueprint(
    get_swaggerui_blueprint(
        "/docs",
        "/openapi.json",
        config={"app_name": "API Détection de Fraude Mobile Money"},
    ),
    url_prefix="/docs",
)
redis_velocity_service = RedisVelocityService()


limiter = Limiter(
    key_func=_rate_limit_key,
    app=app,
    default_limits=[
        _read_setting("RATE_LIMIT_DEFAULT", "1000 per minute")
    ],
    storage_uri=_read_setting("REDIS_URL") or "memory://"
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
    mfa_enabled = db.Column(db.Boolean, nullable=False, default=False)
    mfa_secret = db.Column(db.String(64), nullable=True)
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
    scopes = db.Column(
        db.JSON,
        nullable=False,
        default=lambda: ["predict"],
    )
    expires_at = db.Column(db.DateTime, nullable=True)
    usage_count = db.Column(db.Integer, nullable=False, default=0)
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
        "scopes": _api_key_scopes(api_key),
        "expires_at": api_key.expires_at,
        "usage_count": int(api_key.usage_count or 0),
        "is_active": api_key.is_active,
        "created_at": api_key.created_at,
        "last_used_at": api_key.last_used_at,
        "revoked_at": api_key.revoked_at,
    }


_api_key_tenant_cache = {}


def _hash_api_key(key):
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


ALLOWED_API_KEY_SCOPES = {"predict"}


def _utcnow_naive():
    return datetime.datetime.now(datetime.UTC).replace(tzinfo=None)


def _api_key_scopes(api_key):
    scopes = api_key.scopes
    if scopes is None:
        return ["predict"]
    if not isinstance(scopes, list):
        return []
    return [str(scope) for scope in scopes]


def _api_key_is_expired(api_key):
    return (
        api_key.expires_at is not None
        and api_key.expires_at <= _utcnow_naive()
    )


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


def _resolve_api_key(key):
    env_tenant = tenant_api_keys.get(key)
    if env_tenant:
        return {
            "tenant_id": env_tenant,
            "scopes": set(ALLOWED_API_KEY_SCOPES),
            "api_key_id": None,
            "expires_at": None,
        }

    cached = _api_key_tenant_cache.get(key)
    if cached:
        expires_at = cached.get("expires_at")
        if expires_at is not None and expires_at <= _utcnow_naive():
            return {"expired": True}
        return cached

    api_key = ApiKey.query.filter_by(
        key_hash=_hash_api_key(key),
        is_active=True,
    ).first()
    if api_key is None:
        return None
    if _api_key_is_expired(api_key):
        return {"expired": True}

    tenant = db.session.get(Tenant, api_key.tenant_id)
    tenant_slug = tenant.slug if tenant else "default"
    metadata = {
        "tenant_id": tenant_slug,
        "scopes": set(_api_key_scopes(api_key)),
        "api_key_id": api_key.id,
        "expires_at": api_key.expires_at,
    }
    _api_key_tenant_cache[key] = metadata
    return metadata


def lookup_api_key_tenant(key):
    metadata = _resolve_api_key(key)
    if not metadata or metadata.get("expired"):
        return None
    return metadata["tenant_id"]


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
    verdicts = {
        (verdict or "UNLABELED"): count
        for verdict, count in (
            FraudEvaluationV2.query.filter_by(**tenant_filter)
            .with_entities(
                FraudEvaluationV2.analyst_verdict,
                db.func.count(FraudEvaluationV2.id),
            )
            .group_by(FraudEvaluationV2.analyst_verdict)
            .all()
        )
    }

    return jsonify(
        {
            "total": total,
            "decisions": decisions,
            "risk_levels": risk_levels,
            "analyst_verdicts": verdicts,
        }
    ), 200


@app.route('/v2/pilot/quality', methods=['GET'])
@require_token
@require_admin
def v2_pilot_quality():
    tenant_slug = _user_tenant_slug(request.user)
    rows = (
        FraudEvaluationV2.query.filter_by(tenant_id=tenant_slug)
        .with_entities(
            FraudEvaluationV2.decision,
            FraudEvaluationV2.analyst_verdict,
        )
        .all()
    )
    return jsonify(
        compute_pilot_quality(rows, tenant_id=tenant_slug)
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


def _parse_filter_datetime(value):
    try:
        parsed = datetime.datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(datetime.UTC).replace(tzinfo=None)
    return parsed


def _audit_log_query_for_request():
    tenant_id = _user_tenant_id(request.user)
    query = AuditLog.query.filter_by(tenant_id=tenant_id)

    action = request.args.get("action")
    resource_type = request.args.get("resource_type")
    actor_id = request.args.get("actor_id")
    if action:
        query = query.filter_by(action=action)
    if resource_type:
        query = query.filter_by(resource_type=resource_type)
    if actor_id:
        try:
            query = query.filter_by(actor_id=int(actor_id))
        except (TypeError, ValueError):
            return None, (jsonify({"error": "actor_id invalide"}), 400)

    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    if date_from:
        parsed_from = _parse_filter_datetime(date_from)
        if parsed_from is None:
            return None, (jsonify({"error": "date_from invalide"}), 400)
        query = query.filter(AuditLog.created_at >= parsed_from)
    if date_to:
        parsed_to = _parse_filter_datetime(date_to)
        if parsed_to is None:
            return None, (jsonify({"error": "date_to invalide"}), 400)
        if len(str(date_to)) == 10:
            parsed_to = (
                parsed_to
                + datetime.timedelta(days=1)
                - datetime.timedelta(microseconds=1)
            )
        query = query.filter(AuditLog.created_at <= parsed_to)
    return query, None


def _actor_email_map(entries):
    actor_ids = {
        entry.actor_id
        for entry in entries
        if entry.actor_id is not None
    }
    if not actor_ids:
        return {}
    return {
        user.id: user.email
        for user in User.query.filter(User.id.in_(actor_ids)).all()
    }


def _audit_entry_payload(entry, actor_emails):
    return {
        "id": entry.id,
        "tenant_id": entry.tenant_id,
        "actor_id": entry.actor_id,
        "actor_email": actor_emails.get(entry.actor_id),
        "action": entry.action,
        "resource_type": entry.resource_type,
        "resource_id": entry.resource_id,
        "metadata": entry.metadata_json,
        "created_at": entry.created_at,
    }


@app.route('/v2/audit-logs', methods=['GET'])
@require_token
@require_admin
def v2_audit_logs():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 50, type=int)
    page = max(1, page)
    per_page = min(max(1, per_page), 200)

    query, error = _audit_log_query_for_request()
    if error is not None:
        return error
    total = query.count()
    entries = (
        query.order_by(AuditLog.created_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
        .items
    )
    actor_emails = _actor_email_map(entries)
    pages = (total + per_page - 1) // per_page if total else 0
    return jsonify(
        {
            "logs": [
                _audit_entry_payload(entry, actor_emails)
                for entry in entries
            ],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": pages,
            },
        }
    ), 200


@app.route('/v2/audit-logs/export', methods=['GET'])
@require_token
@require_admin
def v2_audit_logs_export():
    query, error = _audit_log_query_for_request()
    if error is not None:
        return error
    entries = query.order_by(AuditLog.created_at.desc()).all()
    actor_emails = _actor_email_map(entries)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "created_at",
            "action",
            "actor_id",
            "actor_email",
            "resource_type",
            "resource_id",
            "metadata",
        ]
    )
    for entry in entries:
        writer.writerow(
            [
                entry.created_at,
                entry.action,
                entry.actor_id,
                actor_emails.get(entry.actor_id, ""),
                entry.resource_type,
                entry.resource_id,
                json.dumps(entry.metadata_json or {}, ensure_ascii=False),
            ]
        )
    payload = io.BytesIO(output.getvalue().encode("utf-8"))
    return send_file(
        payload,
        mimetype="text/csv",
        as_attachment=True,
        download_name="audit_logs.csv",
    )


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

    raw_scopes = data.get("scopes", ["predict"])
    if not isinstance(raw_scopes, list) or not raw_scopes:
        return jsonify({"error": "scopes doit être une liste non vide"}), 400
    scopes = []
    for scope in raw_scopes:
        if not isinstance(scope, str) or scope not in ALLOWED_API_KEY_SCOPES:
            return jsonify({"error": "scope invalide"}), 400
        if scope not in scopes:
            scopes.append(scope)

    expires_in_days = data.get("expires_in_days")
    expires_at = None
    if expires_in_days is not None:
        if (
            isinstance(expires_in_days, bool)
            or not isinstance(expires_in_days, int)
            or not 1 <= expires_in_days <= 3650
        ):
            return jsonify(
                {
                    "error": (
                        "expires_in_days doit être un entier "
                        "entre 1 et 3650"
                    )
                }
            ), 400
        expires_at = _utcnow_naive() + datetime.timedelta(
            days=expires_in_days
        )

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
        scopes=scopes,
        expires_at=expires_at,
        usage_count=0,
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
        metadata={
            "label": label,
            "key_prefix": api_key.key_prefix,
            "scopes": scopes,
            "expires_in_days": expires_in_days,
        },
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
        api_key.revoked_at = _utcnow_naive()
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
    

_OIDC_DISCOVERY_CACHE = {}


def _oidc_config():
    issuer = _read_setting("OIDC_ISSUER")
    client_id = _read_setting("OIDC_CLIENT_ID")
    client_secret = _read_setting("OIDC_CLIENT_SECRET")
    if not (issuer and client_id and client_secret):
        return None
    redirect_uri = _read_setting("OIDC_REDIRECT_URI") or (
        FRONTEND_URL.rstrip("/") + "/auth/oidc/callback"
    )
    admin_emails = {
        email.strip().lower()
        for email in (_read_setting("OIDC_ADMIN_EMAILS", "") or "").split(",")
        if email.strip()
    }
    allowed_domains = {
        domain.strip().lower()
        for domain in (
            _read_setting("OIDC_ALLOWED_DOMAINS", "") or ""
        ).split(",")
        if domain.strip()
    }
    return {
        "issuer": issuer.rstrip("/"),
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "scopes": _read_setting("OIDC_SCOPES", "openid email profile"),
        "admin_emails": admin_emails,
        "allowed_domains": allowed_domains,
        "tenant_slug": (
            _read_setting("OIDC_DEFAULT_TENANT_SLUG", "default")
            or "default"
        ),
        "auto_provision": (
            _read_setting("OIDC_AUTO_PROVISION", "true") or "true"
        ).lower()
        == "true",
    }


def _fetch_oidc_discovery(issuer):
    now = time.time()
    cached = _OIDC_DISCOVERY_CACHE.get(issuer)
    if cached and now - cached["fetched_at"] < 3600:
        return cached["document"]
    url = issuer.rstrip("/") + "/.well-known/openid-configuration"
    with urllib.request.urlopen(url, timeout=5) as response:
        document = json.loads(response.read().decode("utf-8"))
    required = (
        "authorization_endpoint",
        "token_endpoint",
        "jwks_uri",
        "issuer",
    )
    if not all(document.get(key) for key in required):
        raise ValueError("Document OIDC incomplet")
    _OIDC_DISCOVERY_CACHE[issuer] = {
        "fetched_at": now,
        "document": document,
    }
    return document


def _tenant_for_slug(slug):
    tenant = Tenant.query.filter_by(slug=slug).first()
    if tenant is None:
        tenant = Tenant(slug=slug, name=slug)
        db.session.add(tenant)
        db.session.commit()
    return tenant


def _provision_oidc_user(claims, config):
    email = (
        claims.get("email") or claims.get("preferred_username") or ""
    ).strip().lower()
    if not email or "@" not in email:
        raise ValueError("Email OIDC absent")
    domain = email.rsplit("@", 1)[1]
    if config["allowed_domains"] and domain not in config["allowed_domains"]:
        raise PermissionError("Domaine email non autorisé")

    user = User.query.filter_by(email=email).first()
    if user is not None:
        if not user.is_active:
            raise PermissionError("Compte désactivé")
        return user
    if not config["auto_provision"]:
        raise PermissionError("Compte non provisionné")

    tenant = _tenant_for_slug(config["tenant_slug"])
    role = "admin" if email in config["admin_emails"] else "user"
    random_password = secrets.token_urlsafe(32)
    user = User(
        tenant_id=tenant.id,
        email=email,
        password_hash=bcrypt.hashpw(
            random_password.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8"),
        role=role,
        must_change_password=False,
        mfa_enabled=False,
    )
    db.session.add(user)
    db.session.commit()
    audit_event(
        "user.oidc_provisioned",
        tenant_id=tenant.id,
        resource_type="user",
        resource_id=str(user.id),
        metadata={"role": role},
    )
    return user


@app.route('/auth/oidc/status', methods=['GET'])
def oidc_status():
    return jsonify({"enabled": _oidc_config() is not None}), 200


@app.route('/auth/oidc/login', methods=['GET'])
def oidc_login():
    config = _oidc_config()
    if config is None:
        return jsonify({"error": "SSO OIDC non configuré"}), 503
    try:
        discovery = _fetch_oidc_discovery(config["issuer"])
    except Exception:
        return jsonify({"error": "Fournisseur OIDC indisponible"}), 502

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    session["oidc_state"] = state
    session["oidc_nonce"] = nonce
    params = urlencode(
        {
            "response_type": "code",
            "client_id": config["client_id"],
            "redirect_uri": config["redirect_uri"],
            "scope": config["scopes"],
            "state": state,
            "nonce": nonce,
        }
    )
    separator = (
        "&" if "?" in discovery["authorization_endpoint"] else "?"
    )
    return redirect(discovery["authorization_endpoint"] + separator + params)


@app.route('/auth/oidc/callback', methods=['GET'])
def oidc_callback():
    config = _oidc_config()
    if config is None:
        return jsonify({"error": "SSO OIDC non configuré"}), 503

    oidc_error = request.args.get("error")
    if oidc_error:
        return redirect(
            FRONTEND_URL.rstrip("/")
            + "/login?oidc_error="
            + quote(oidc_error)
        )

    state = request.args.get("state")
    expected_state = session.pop("oidc_state", None)
    expected_nonce = session.pop("oidc_nonce", None)
    if (
        not state
        or not expected_state
        or not hmac.compare_digest(state, expected_state)
    ):
        return jsonify({"error": "state OIDC invalide"}), 400

    code = request.args.get("code")
    if not code:
        return jsonify({"error": "code OIDC manquant"}), 400

    try:
        discovery = _fetch_oidc_discovery(config["issuer"])
        token_payload = urlencode(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": config["redirect_uri"],
                "client_id": config["client_id"],
                "client_secret": config["client_secret"],
            }
        ).encode("utf-8")
        token_request = urllib.request.Request(
            discovery["token_endpoint"],
            data=token_payload,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(token_request, timeout=10) as response:
            token_response = json.loads(
                response.read().decode("utf-8")
            )
        id_token = token_response.get("id_token")
        if not id_token:
            raise ValueError("id_token absent")

        jwk_client = jwt.PyJWKClient(
            discovery["jwks_uri"],
            cache_keys=True,
        )
        signing_key = jwk_client.get_signing_key_from_jwt(id_token)
        allowed_algorithms = [
            algorithm
            for algorithm in discovery.get(
                "id_token_signing_alg_values_supported",
                ["RS256"],
            )
            if isinstance(algorithm, str)
            and algorithm.startswith(("RS", "ES", "PS"))
        ] or ["RS256"]
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=allowed_algorithms,
            audience=config["client_id"],
            issuer=discovery.get("issuer", config["issuer"]),
        )
        token_nonce = claims.get("nonce")
        if (
            not expected_nonce
            or not token_nonce
            or not hmac.compare_digest(str(token_nonce), expected_nonce)
        ):
            raise ValueError("nonce OIDC invalide")

        user_record = _provision_oidc_user(claims, config)
    except PermissionError as exc:
        return redirect(
            FRONTEND_URL.rstrip("/")
            + "/login?oidc_error="
            + quote(str(exc))
        )
    except Exception as exc:
        logging.warning("[OIDC] callback failed: %s", exc)
        return redirect(
            FRONTEND_URL.rstrip("/")
            + "/login?oidc_error=oidc_failed"
        )

    _access_token, refresh_token = _build_user_tokens(user_record)
    response = redirect(
        FRONTEND_URL.rstrip("/") + "/login?oidc=1"
    )
    response = _set_refresh_cookie(response, refresh_token)
    logging.info(
        "[SECURITY] OIDC login user_id=%s",
        user_record.id,
    )
    return response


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
            if user_record.mfa_enabled:
                now = datetime.datetime.now(datetime.UTC)
                mfa_token = jwt.encode(
                    {
                        "type": "mfa",
                        "sub": str(user_record.id),
                        "email": user_record.email,
                        "jti": str(uuid.uuid4()),
                        "exp": now + datetime.timedelta(minutes=5),
                    },
                    JWT_SECRET,
                    algorithm="HS256",
                )
                return jsonify(
                    {
                        "mfa_required": True,
                        "mfa_token": mfa_token,
                        "message": "Code de vérification requis",
                    }
                ), 200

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

@app.route('/login/mfa', methods=['POST'])
@limiter.limit("10 per minute")
def login_mfa():
    data = request.get_json(silent=True) or {}
    mfa_token = data.get("mfa_token")
    code = data.get("code")

    if not mfa_token or not code:
        return jsonify({"error": "mfa_token et code requis"}), 400
    if is_token_blacklisted(mfa_token):
        return jsonify({"error": "Jeton MFA invalide"}), 401

    try:
        decoded = jwt.decode(
            mfa_token,
            JWT_SECRET,
            algorithms=["HS256"],
        )
    except jwt.ExpiredSignatureError:
        return jsonify({"error": "Jeton MFA expiré"}), 401
    except jwt.InvalidTokenError:
        return jsonify({"error": "Jeton MFA invalide"}), 401

    if decoded.get("type") != "mfa":
        return jsonify({"error": "Jeton MFA invalide"}), 401

    user_record = _current_user_record(decoded)
    if (
        user_record is None
        or not user_record.is_active
        or not user_record.mfa_enabled
    ):
        return jsonify({"error": "Jeton MFA invalide"}), 401

    if not _verify_totp(user_record.mfa_secret, code):
        return jsonify({"error": "Code MFA invalide"}), 401

    blacklist_token(mfa_token, reason="mfa_used")
    user_record.last_login_at = datetime.datetime.now(datetime.UTC)
    db.session.commit()

    access_token, refresh_token = _build_user_tokens(user_record)
    must_change_password = bool(user_record.must_change_password)
    response = jsonify(
        {
            "message": "Login réussi",
            "access_token": access_token,
            "must_change_password": must_change_password,
            "user": {
                "email": user_record.email,
                "role": user_record.role,
                "must_change_password": must_change_password,
            },
        }
    )
    response = _set_refresh_cookie(response, refresh_token)
    logging.info(
        "[SECURITY] MFA login user_id=%s",
        user_record.id,
    )
    return response, 200


def _current_user_record(user_claims):
    user_record = None
    if user_claims.get("sub"):
        try:
            user_record = db.session.get(User, int(user_claims["sub"]))
        except (TypeError, ValueError):
            user_record = None
    if user_record is None:
        user_record = User.query.filter_by(
            email=user_claims.get("email")
        ).first()
    return user_record


@app.route('/v2/auth/mfa/status', methods=['GET'])
@require_token
def mfa_status():
    user_record = _current_user_record(request.user)
    if user_record is None:
        return jsonify({"error": "Utilisateur introuvable"}), 404
    return jsonify({"mfa_enabled": bool(user_record.mfa_enabled)}), 200


@app.route('/v2/auth/mfa/setup', methods=['POST'])
@require_token
def mfa_setup():
    user_record = _current_user_record(request.user)
    if user_record is None:
        return jsonify({"error": "Utilisateur introuvable"}), 404
    if user_record.mfa_enabled:
        return jsonify({"error": "MFA déjà activée"}), 400

    secret = _generate_totp_secret()
    user_record.mfa_secret = secret
    db.session.commit()
    return jsonify(
        {
            "secret": secret,
            "otpauth_uri": _totp_uri(secret, user_record.email),
            "mfa_enabled": False,
        }
    ), 200


@app.route('/v2/auth/mfa/enable', methods=['POST'])
@require_token
def mfa_enable():
    data = request.get_json(silent=True) or {}
    code = data.get("code")
    user_record = _current_user_record(request.user)
    if user_record is None:
        return jsonify({"error": "Utilisateur introuvable"}), 404
    if user_record.mfa_enabled:
        return jsonify({"error": "MFA déjà activée"}), 400
    if not user_record.mfa_secret:
        return jsonify({"error": "Configuration MFA absente"}), 400
    if not _verify_totp(user_record.mfa_secret, code):
        return jsonify({"error": "Code MFA invalide"}), 401

    user_record.mfa_enabled = True
    db.session.commit()
    audit_event(
        "user.mfa_enabled",
        tenant_id=user_record.tenant_id,
        actor_id=user_record.id,
        resource_type="user",
        resource_id=str(user_record.id),
    )
    return jsonify({"message": "MFA activée", "mfa_enabled": True}), 200


@app.route('/v2/auth/mfa/disable', methods=['POST'])
@require_token
def mfa_disable():
    data = request.get_json(silent=True) or {}
    code = data.get("code")
    current_password = data.get("current_password")
    user_record = _current_user_record(request.user)
    if user_record is None:
        return jsonify({"error": "Utilisateur introuvable"}), 404
    if not user_record.mfa_enabled:
        return jsonify({"error": "MFA déjà désactivée"}), 400
    if not current_password or not bcrypt.checkpw(
        current_password.encode("utf-8"),
        user_record.password_hash.encode("utf-8"),
    ):
        return jsonify({"error": "Mot de passe actuel incorrect"}), 401
    if not _verify_totp(user_record.mfa_secret, code):
        return jsonify({"error": "Code MFA invalide"}), 401

    user_record.mfa_enabled = False
    user_record.mfa_secret = None
    db.session.commit()
    audit_event(
        "user.mfa_disabled",
        tenant_id=user_record.tenant_id,
        actor_id=user_record.id,
        resource_type="user",
        resource_id=str(user_record.id),
    )
    return jsonify({"message": "MFA désactivée", "mfa_enabled": False}), 200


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
