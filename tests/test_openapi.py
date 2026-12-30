import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_openapi_endpoint_is_valid(backend_app):
    response = backend_app.app.test_client().get("/openapi.json")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["openapi"].startswith("3.0")
    expected_paths = {
        "/predict",
        "/v2/predict",
        "/v2/audit-logs",
        "/v2/audit-logs/export",
        "/v2/api-keys",
        "/v2/pilot/quality",
        "/v2/auth/mfa/setup",
        "/auth/oidc/login",
        "/system/health",
    }
    assert expected_paths.issubset(payload["paths"].keys())
    assert {
        "ApiKeyAuth",
        "BearerAuth",
    }.issubset(payload["components"]["securitySchemes"].keys())
    assert "exportAuditLogs" == payload["paths"]["/v2/audit-logs/export"][
        "get"
    ]["operationId"]


def test_swagger_docs_page_is_served(backend_app):
    response = backend_app.app.test_client().get("/docs/")

    assert response.status_code == 200
    assert b"swagger-ui" in response.data.lower()


def test_postman_collection_is_valid_and_complete():
    path = PROJECT_ROOT / "docs" / "postman_collection.json"
    collection = json.loads(path.read_text(encoding="utf-8"))

    assert collection["info"]["schema"].startswith(
        "https://schema.getpostman.com/json/collection/v2.1.0"
    )
    assert len(collection["item"]) == 6

    names = {item["name"] for item in collection["item"]}
    assert {
        "Healthcheck",
        "Transaction légitime",
        "Pass-through",
        "SIM Swap",
        "Ingénierie sociale",
        "Idempotence",
    }.issubset(names)
