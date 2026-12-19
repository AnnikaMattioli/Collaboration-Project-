import os

# Tests never contact a real database or require a developer .env.
os.environ["DATABASE_URL"] = "postgresql+psycopg://test:test@127.0.0.1:1/test"
os.environ["CORS_ORIGINS"] = '["http://localhost:3000"]'

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app import main


@pytest.fixture
def client():
    with TestClient(main.create_app()) as test_client:
        yield test_client


def test_health_checks_database_and_returns_timestamp(client, monkeypatch):
    calls = []
    monkeypatch.setattr(main, "check_database", lambda: calls.append(True))
    response = client.get("/health")
    assert response.status_code == 200
    assert calls == [True]
    assert response.json()["database"] == "ok"
    assert response.json()["checked_at"].endswith(("Z", "+00:00"))
    assert response.headers["x-request-id"]


def test_database_failure_is_reported_without_connection_details(client, monkeypatch):
    def fail():
        raise OperationalError("secret connection string", {}, Exception("private detail"))

    monkeypatch.setattr(main, "check_database", fail)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
    assert "secret" not in response.text
    assert "private" not in response.text


def test_planned_route_is_not_fake_data(client):
    response = client.get("/stories")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_404"
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]


def test_cors_allows_only_configured_origin(client):
    headers = {"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"}
    allowed = client.options("/health", headers=headers)
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    headers["Origin"] = "https://untrusted.example"
    denied = client.options("/health", headers=headers)
    assert denied.status_code == 400
    assert "access-control-allow-origin" not in denied.headers


def test_unexpected_failure_has_safe_error_and_cors(client, monkeypatch):
    def fail():
        raise RuntimeError("private detail")

    monkeypatch.setattr(main, "check_database", fail)
    response = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "private detail" not in response.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
