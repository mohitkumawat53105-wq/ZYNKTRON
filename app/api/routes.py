"""
API Route Definitions.

Exposes REST endpoints for health, model availability, routing/generation,
request history, aggregate analytics, experiments, and safe system metadata.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query

from app import __version__
from app.config import settings
from app.schemas import (
    AnalyticsResponse,
    ErrorResponse,
    ExperimentsResponse,
    HealthResponse,
    HistoryResponse,
    ModelsResponse,
    RouteRequest,
    RouteResponse,
    SystemInfoResponse,
)
from app.services.experiments import load_experiments
from app.services.orchestrator import orchestrator
from app.storage.database import db_repository

router = APIRouter()


# ── Health ──────────────────────────────────────────────────


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Service health check."""
    return HealthResponse(status="ok", version=__version__)


# ── Models ──────────────────────────────────────────────────


@router.get("/models", response_model=ModelsResponse)
def list_models():
    """Return configured model targets and honest availability details."""
    models = orchestrator.list_available_models()
    return ModelsResponse(
        models=models,
        checked_at=datetime.now(timezone.utc).isoformat(),
    )


# ── Route (main generation endpoint) ───────────────────────


@router.post(
    "/route",
    response_model=RouteResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Validation or manual parameter error"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)
def route_request(request: RouteRequest):
    """
    Accept a prompt, classify it, route to the best model (or manual override),
    execute generation with bounded fallback, log performance, and return result.

    Provider failures are returned as HTTP 200 with status="failure" so the UI
    can display routing and error metadata. Validation failures use HTTP 400.
    """
    try:
        return orchestrator.process(request)
    except ValueError as val_err:
        raise HTTPException(status_code=400, detail=str(val_err))
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Routing execution failed. Check the backend logs for details.",
        )


# ── History ─────────────────────────────────────────────────


@router.get("/history", response_model=HistoryResponse)
def get_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=32),
    provider: str | None = Query(default=None, max_length=32),
    status: str | None = Query(default=None, max_length=16),
    mode: str | None = Query(default=None, max_length=16),
):
    """Return recent request metadata with optional search and filters."""
    records = db_repository.get_history(
        limit=limit,
        offset=offset,
        search=search,
        category=category,
        provider=provider,
        status=status,
        mode=mode,
    )
    total = db_repository.get_total_count(
        search=search,
        category=category,
        provider=provider,
        status=status,
        mode=mode,
    )
    return HistoryResponse(
        records=records,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(records) < total,
    )


# ── Analytics ───────────────────────────────────────────────


@router.get("/analytics", response_model=AnalyticsResponse)
def get_analytics(
    days: int = Query(
        default=settings.ANALYTICS_DEFAULT_DAYS,
        ge=1,
        le=365,
        description="Window for the daily time series.",
    ),
):
    """Return aggregate performance, token, and time-series metrics."""
    return db_repository.get_analytics(days=days)


# ── Experiments ─────────────────────────────────────────────


@router.get("/experiments", response_model=ExperimentsResponse)
def get_experiments():
    """Return real on-disk benchmark reports with provenance metadata."""
    return load_experiments()


# ── System information ──────────────────────────────────────


@router.get("/system/info", response_model=SystemInfoResponse)
def get_system_info():
    """Expose safe runtime configuration for the dashboard. Never returns secrets."""
    coding_model = settings.OLLAMA_CODING_MODEL
    distinct_fallback = bool(
        settings.cloud_active
        or (coding_model and coding_model != settings.OLLAMA_MODEL)
    )
    return SystemInfoResponse(
        version=__version__,
        api_host=settings.API_HOST,
        api_port=settings.API_PORT,
        request_timeout_seconds=settings.REQUEST_TIMEOUT_SECONDS,
        max_prompt_length=settings.MAX_PROMPT_LENGTH,
        default_classifier=settings.DEFAULT_CLASSIFIER,
        ollama_model=settings.OLLAMA_MODEL,
        ollama_coding_model=settings.OLLAMA_CODING_MODEL,
        ollama_base_url=settings.OLLAMA_BASE_URL,
        ollama_num_ctx=settings.OLLAMA_NUM_CTX,
        ollama_think=settings.OLLAMA_THINK,
        gemini_model=settings.GEMINI_MODEL,
        gemini_configured=settings.gemini_available,
        gemini_enabled=settings.GEMINI_ENABLED,
        gemini_active=settings.gemini_active,
        openai_model=settings.OPENAI_MODEL,
        openai_base_url=settings.OPENAI_BASE_URL,
        openai_configured=settings.openai_available,
        openai_enabled=settings.OPENAI_ENABLED,
        openai_active=settings.openai_active,
        cloud_provider=settings.cloud_provider,
        store_prompts=settings.STORE_PROMPTS,
        default_temperature=settings.DEFAULT_TEMPERATURE,
        default_top_p=settings.DEFAULT_TOP_P,
        default_max_tokens=settings.DEFAULT_MAX_TOKENS,
        max_output_tokens=settings.MAX_OUTPUT_TOKENS,
        analytics_default_days=settings.ANALYTICS_DEFAULT_DAYS,
        distinct_fallback_configured=distinct_fallback,
    )
