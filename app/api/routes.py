"""
API Route Definitions.

Exposes REST endpoints for health, model availability, routing/generation,
request history, aggregate analytics, experiments, and safe system metadata.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException, Query

from app import __version__
from app.config import settings
from app.providers import ProviderAuthenticationError, ProviderUnavailable
from app.schemas import (
    AnalyticsResponse,
    DiscoveredModel,
    ErrorResponse,
    ExperimentsResponse,
    HealthResponse,
    HistoryResponse,
    ModelsResponse,
    ProviderModelsResponse,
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


@router.post("/models/discover", response_model=ProviderModelsResponse)
def discover_models(
    x_provider_api_key: str | None = Header(
        default=None,
        alias="X-Provider-API-Key",
        description="Caller-supplied cloud API key (any OpenAI-compatible provider). Never stored.",
    ),
):
    """
    Read the provider's model catalog with a caller-supplied API key.

    The key is forwarded as a bearer token to the configured OpenAI-compatible
    endpoint for one GET /models call and one minimal chat probe. The probe is
    required because some providers expose their catalog anonymously, so the
    listing alone cannot prove the key is valid. The key is never written to
    disk, the database, logs, or the response. Browser clients should keep it
    in memory.
    """
    api_key = (x_provider_api_key or "").strip()
    if not api_key or len(api_key) > 512:
        raise HTTPException(
            status_code=400,
            detail="Provide a non-empty provider API key (max 512 characters).",
        )

    try:
        result = orchestrator.discover_models(api_key)
    except ProviderAuthenticationError as exc:
        raise HTTPException(
            status_code=401,
            detail="The provider rejected this API key. Check that it is valid and active.",
        ) from exc
    except ProviderUnavailable as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not load models from the provider: {exc}",
        ) from exc

    return ProviderModelsResponse(
        provider="openai",
        base_url=settings.CLOUD_BASE_URL,
        count=len(result.models),
        models=[DiscoveredModel(**entry) for entry in result.models],
        validated=result.validated,
        validation_detail=result.detail,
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
def route_request(
    request: RouteRequest,
    x_provider_api_key: str | None = Header(
        default=None,
        alias="X-Provider-API-Key",
        description=(
            "Optional caller-supplied cloud API key (any OpenAI-compatible "
            "provider) for this request only. Never stored."
        ),
    ),
):
    """
    Accept a prompt, classify it, route to the best model (or manual override),
    execute generation with bounded fallback, log performance, and return result.

    Provider failures are returned as HTTP 200 with status="failure" so the UI
    can display routing and error metadata. Validation failures use HTTP 400.
    """
    provider_api_key = (x_provider_api_key or "").strip() or None
    if provider_api_key and len(provider_api_key) > 512:
        raise HTTPException(
            status_code=400,
            detail="Provider API key must be 512 characters or fewer.",
        )
    try:
        return orchestrator.process(request, provider_api_key=provider_api_key)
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
        cloud_model=settings.CLOUD_MODEL,
        cloud_base_url=settings.CLOUD_BASE_URL,
        cloud_configured=settings.cloud_available,
        cloud_enabled=settings.CLOUD_ENABLED,
        cloud_active=settings.cloud_active,
        cloud_provider=settings.cloud_provider,
        store_prompts=settings.STORE_PROMPTS,
        default_temperature=settings.DEFAULT_TEMPERATURE,
        default_top_p=settings.DEFAULT_TOP_P,
        default_max_tokens=settings.DEFAULT_MAX_TOKENS,
        max_output_tokens=settings.MAX_OUTPUT_TOKENS,
        analytics_default_days=settings.ANALYTICS_DEFAULT_DAYS,
        distinct_fallback_configured=distinct_fallback,
    )
