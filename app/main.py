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
    print(f"[RouteLLM] v{__version__} starting up...")
    yield
    print("[RouteLLM] shutting down...")


app = FastAPI(
    title="RouteLLM",
    description="Intelligent Multi-Model Routing and Optimization System",
    version=__version__,
    lifespan=lifespan,
)

# API auth is registered first so it becomes the inner layer: CORS below is
# added afterwards and therefore stays outermost, answering OPTIONS preflights
# without them ever hitting the token check. No-op while API_AUTH_TOKEN is
# empty (the local default).
app.add_middleware(ApiAuthMiddleware)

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


# ── Built React UI (optional, same origin) ─────────────────────
# When frontend/dist exists (`npm run build`), the API also serves the
# dashboard: one process, one port, one origin. That is what lets the site open
# on any device — phones call relative URLs like /route, so there is no
# hardcoded host and no CORS preflight. Registered after the API router so
# /route, /models, /analytics, ... always win over the SPA fallback.
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

if (FRONTEND_DIST / "index.html").is_file():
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
        return FileResponse(FRONTEND_DIST / "index.html")
