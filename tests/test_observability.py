import json
import logging
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.observability import JsonLogFormatter


def test_json_formatter_outputs_structured_access_log():
    record = logging.LogRecord(
        name="fraud.access",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="http_request",
        args=(),
        exc_info=None,
    )
    record.request_id = "request-123"
    record.method = "GET"
    record.path = "/system/health"
    record.status = 200
    record.duration_ms = 12.5
    record.tenant_id = "default"

    payload = json.loads(JsonLogFormatter().format(record))

    assert payload["message"] == "http_request"
    assert payload["request_id"] == "request-123"
    assert payload["status"] == 200
    assert payload["duration_ms"] == 12.5
    assert "password" not in payload


def test_request_id_header_is_preserved_or_replaced(client, caplog):
    with caplog.at_level(logging.INFO, logger="fraud.access"):
        response = client.get(
            "/system/health",
            headers={"X-Request-ID": "partner-request-42"},
        )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "partner-request-42"
    matching = [
        record
        for record in caplog.records
        if getattr(record, "request_id", None) == "partner-request-42"
    ]
    assert matching
    assert matching[0].path == "/system/health"

    malicious = client.get(
        "/system/health",
        headers={"X-Request-ID": "bad id with spaces"},
    )
    assert malicious.headers["X-Request-ID"] != "bad id with spaces"
    assert len(malicious.headers["X-Request-ID"]) == 32
