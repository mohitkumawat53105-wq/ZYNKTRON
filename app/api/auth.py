"""
API authentication middleware.

Optional bearer-token gate in front of every endpoint except /health
(load-balancer and container probes must keep working without secrets).
Authentication is disabled entirely when API_AUTH_TOKEN is empty, which
keeps local development and the existing test suite unchanged.

The token is compared in constant time and is never logged or echoed.
"""

from __future__ import annotations

import secrets

from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import settings

# Probes must never require credentials.
_PUBLIC_PATHS = frozenset({"/health"})


def _bearer_token(headers: dict[str, str]) -> str | None:
    """Return the token from `Authorization: Bearer ...` or `X-API-Token`."""
    authorization = headers.get("authorization", "")
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() == "bearer" and value.strip():
        return value.strip()
    api_token = headers.get("x-api-token", "")
    return api_token.strip() or None


class ApiAuthMiddleware:
    """ASGI middleware: 401 every request that lacks the configured token."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Auth off, non-HTTP scopes (lifespan/websocket), CORS preflights, and
        # public probes pass straight through. CORSMiddleware is registered as
        # the outer layer, so preflights are answered before reaching here.
        if scope["type"] != "http" or not settings.auth_enabled:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "").rstrip("/") or "/"
        if scope.get("method") == "OPTIONS" or path in _PUBLIC_PATHS:
            await self.app(scope, receive, send)
            return

        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        expected = settings.API_AUTH_TOKEN.strip()
        provided = _bearer_token(headers)
        if provided is None or not secrets.compare_digest(
            provided.encode("utf-8"), expected.encode("utf-8")
        ):
            from starlette.responses import JSONResponse

            response = JSONResponse(
                {"detail": "Missing or invalid API token."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
