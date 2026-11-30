"""
FastAPI application factory and startup configuration.

This is the entry point for the backend server.
Run with: uvicorn app.main:app --reload
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
