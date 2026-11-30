"""
API authentication tests.

Covers both states of the opt-in token gate:
- default (API_AUTH_TOKEN empty) → everything open, as today;
- configured → 401 without/with a wrong token, 200 with the right one,
  while /health stays open for probes.

The middleware reads settings at request time, so the token can be toggled
per test without reimporting the app.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

TOKEN = "test-token-123"


@pytest.fixture
def auth_client():
    """Test client with a token configured, restored afterwards."""
    previous = settings.API_AUTH_TOKEN
    settings.API_AUTH_TOKEN = TOKEN
    try:
        with TestClient(app) as c:
            yield c
    finally:
        settings.API_AUTH_TOKEN = previous


def test_auth_disabled_by_default(client: TestClient) -> None:
    """Empty API_AUTH_TOKEN keeps every endpoint open (local dev default)."""
    assert settings.API_AUTH_TOKEN == ""
    assert client.get("/health").status_code == 200
    assert client.get("/models").status_code == 200


def test_missing_token_is_rejected(auth_client: TestClient) -> None:
    response = auth_client.get("/models")
    assert response.status_code == 401
    assert response.headers.get("WWW-Authenticate") == "Bearer"
    assert "token" in response.json()["detail"].lower()


def test_wrong_token_is_rejected(auth_client: TestClient) -> None:
    for header_name, header_value in (
        ("Authorization", "Bearer wrong-token"),
        ("Authorization", "Bearer"),  # scheme without value
        ("Authorization", "Basic dXNlcjpwdw=="),  # wrong scheme
        ("X-API-Token", "wrong-token"),
    ):
        response = auth_client.get(
            "/models", headers={header_name: header_value}
        )
        assert response.status_code == 401, (header_name, header_value)


def test_correct_token_is_accepted(auth_client: TestClient) -> None:
    bearer = auth_client.get(
        "/models", headers={"Authorization": f"Bearer {TOKEN}"}
    )
    assert bearer.status_code == 200

    api_token = auth_client.get("/models", headers={"X-API-Token": TOKEN})
    assert api_token.status_code == 200


def test_health_stays_open(auth_client: TestClient) -> None:
    """Probes must never need credentials."""
    assert auth_client.get("/health").status_code == 200


def test_docs_and_all_endpoints_protected(auth_client: TestClient) -> None:
    """Every route except /health requires the token."""
    for path in ("/docs", "/models", "/analytics", "/history", "/system/info"):
        assert auth_client.get(path).status_code == 401, path

    assert auth_client.post("/route", json={"prompt": "hi"}).status_code == 401


def test_cors_preflight_not_blocked_by_auth() -> None:
    """OPTIONS must be answered by CORS before the token check."""
    previous = settings.API_AUTH_TOKEN
    settings.API_AUTH_TOKEN = TOKEN
    try:
        with TestClient(app) as c:
            response = c.options(
                "/route",
                headers={
                    "Origin": "http://localhost:5173",
                    "Access-Control-Request-Method": "POST",
                },
            )
            assert response.status_code == 200
            assert response.headers.get("access-control-allow-origin")
    finally:
        settings.API_AUTH_TOKEN = previous
