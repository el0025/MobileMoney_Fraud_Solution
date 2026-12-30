"""Structured logging and request correlation for production operations."""

from __future__ import annotations

import datetime
import json
import logging
import os
import re
import time
import uuid

from flask import g, request


REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
ACCESS_LOGGER = logging.getLogger("fraud.access")
LOG_FIELDS = (
    "request_id",
    "method",
    "path",
    "status",
    "duration_ms",
    "tenant_id",
)


class JsonLogFormatter(logging.Formatter):
    """Emit one JSON object per line, with no request body or secret field."""

    def format(self, record):
        payload = {
            "timestamp": datetime.datetime.now(datetime.UTC)
            .isoformat()
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in LOG_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging():
    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)

    json_handler = next(
        (
            handler
            for handler in root.handlers
            if getattr(handler, "_fraud_json_handler", False)
        ),
        None,
    )
    if json_handler is None:
        json_handler = logging.StreamHandler()
        json_handler._fraud_json_handler = True
        json_handler.setFormatter(JsonLogFormatter())
        root.addHandler(json_handler)
    return root


def _request_id_from_header():
    supplied = request.headers.get("X-Request-ID", "").strip()
    if REQUEST_ID_PATTERN.fullmatch(supplied):
        return supplied
    return uuid.uuid4().hex


def register_request_logging(app):
    @app.before_request
    def start_request_context():
        g.request_id = _request_id_from_header()
        g.request_started_at = time.perf_counter()

    @app.after_request
    def log_request_completion(response):
        request_id = getattr(g, "request_id", None) or _request_id_from_header()
        started_at = getattr(g, "request_started_at", None)
        duration_ms = (
            round((time.perf_counter() - started_at) * 1000, 2)
            if started_at is not None
            else None
        )
        tenant_id = getattr(request, "tenant_id", None)
        if tenant_id is None and hasattr(request, "user"):
            tenant_id = request.user.get("tenant_id")

        ACCESS_LOGGER.info(
            "http_request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
                "tenant_id": tenant_id,
            },
        )
        response.headers["X-Request-ID"] = request_id
        return response

    return app
