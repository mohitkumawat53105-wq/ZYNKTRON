"""
FastAPI application factory and startup configuration.

This is the entry point for the backend server.
Run with: uvicorn app.main:app --reload
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders

from app import __version__
from app.api.auth import ApiAuthMiddleware
from app.api.routes import router
from app.config import settings


@asynccontextmanager
async def lifespan(application: FastAPI):
    """
    Application lifespan — runs on startup and shutdown.
    """
    # ASCII-only logs avoid Windows cp1252 UnicodeEncodeError crashes.
    print(f"[MavRoutiq] v{__version__} starting up...")
    yield
    print("[MavRoutiq] shutting down...")


app = FastAPI(
    title="MavRoutiq",
    description="Intelligent Multi-Model Routing and Optimization System",
    version=__version__,
    lifespan=lifespan,
)

# ── Built React UI (optional, same origin) ─────────────────────
# When frontend/dist exists (`npm run build`), the API also serves the
# dashboard: one process, one port, one origin. That is what lets the site open
# on any device — phones call relative URLs like /route, so there is no
# hardcoded host and no CORS preflight.
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
UI_SHELL = FRONTEND_DIST / "index.html"
UI_AVAILABLE = UI_SHELL.is_file()

# Frontend routes. Several of these (/models, /history, /analytics,
# /experiments) share their path with a real API endpoint, so the request's
# Accept header decides who answers: a browser address-bar load or refresh
# sends Accept: text/html and must receive the app shell, while JSON clients
# (the React bundle, curl, the Streamlit dashboard) keep hitting the API.
_SPA_ROUTES = frozenset(
    {"/", "/overview", "/playground", "/models", "/analytics", "/history", "/experiments", "/architecture"}
)


class SpaHtmlMiddleware:
    """
    Answer HTML-preferred GETs to UI routes with the built app shell.

    Without this, refreshing /history in a browser would render raw JSON,
    because the API route of the same name is registered first and wins.
    Registered between CORS and ApiAuthMiddleware: CORS still answers
    preflights, and the static shell stays reachable without a bearer token
    (a browser cannot attach one to a navigation) while every API call the
    shell makes afterwards is still token-checked.

    Colliding paths (/models, /history, /analytics, /experiments) return a
    different entity based on Accept. They must say so with ``Vary: Accept``
    and must not be stored: otherwise a browser that cached the HTML shell
    for /experiments can replay it for the dashboard's own JSON fetch, which
    is exactly the failure that made the Experiments page render empty.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") == "http" and scope.get("method") == "GET":
            path = scope.get("path", "").rstrip("/") or "/"
            accept = b" ".join(
                value for key, value in scope.get("headers", ()) if key == b"accept"
            ).decode("latin-1", "replace")
            if path in _SPA_ROUTES:
                async def send_with_cache_headers(message):
                    if message["type"] == "http.response.start":
                        headers = MutableHeaders(scope=message)
                        vary = headers.get("vary", "")
                        parts = [part.strip().lower() for part in vary.split(",") if part.strip()]
                        if "accept" not in parts:
                            headers["vary"] = f"{vary}, Accept" if vary else "Accept"
                        headers["cache-control"] = "no-store"
                    await send(message)

                if "text/html" in accept:
                    await FileResponse(UI_SHELL)(scope, receive, send_with_cache_headers)
                else:
                    await self.app(scope, receive, send_with_cache_headers)
                return
        await self.app(scope, receive, send)


# Middleware order matters: user middleware is stacked with the last
# add_middleware outermost, so this sequence yields CORS -> SpaHtml -> auth.
app.add_middleware(ApiAuthMiddleware)
if UI_AVAILABLE:
    app.add_middleware(SpaHtmlMiddleware)

# Allow the local React dev server and Streamlit to call the API.
# Keep this explicit rather than a wildcard so browser credential rules and
# future deployments stay predictable.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all API routes
app.include_router(router)


if UI_AVAILABLE:
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="ui-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        """
        Serve a built file when it exists, otherwise index.html.

        The index.html fallback is what makes browser refresh work on deep
        links such as /playground or /history: the server has no such file, so
        it returns the app shell and React Router restores the view.
        """
        if full_path:
            candidate = (FRONTEND_DIST / full_path).resolve()
            # Refuse path traversal (e.g. ../../.env) before touching disk.
            if candidate.is_relative_to(FRONTEND_DIST.resolve()) and candidate.is_file():
                return FileResponse(candidate)
        # The shell points at content-hashed assets; never let a client pin an
        # old shell across a deploy. Unknown UI paths also vary on Accept.
        return FileResponse(
            FRONTEND_DIST / "index.html",
            headers={"Cache-Control": "no-store", "Vary": "Accept"},
        )
