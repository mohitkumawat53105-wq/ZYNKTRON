"""
ZYNKTRON — Shared Pydantic schemas.

These are the contracts that every component codes against.
API request/response models, internal data classes, and
enumerations live here so there is a single source of truth.
"""

from __future__ import annotations

import enum
from typing import Any

from pydantic import BaseModel, Field


# ── Enumerations ────────────────────────────────────────────


class TaskCategory(str, enum.Enum):
    """Supported prompt classification categories."""
    GENERAL = "general"
    CODING = "coding"
    MATH = "math"
    REASONING = "reasoning"
    SUMMARIZATION = "summarization"
    UNKNOWN = "unknown"


class RoutingMode(str, enum.Enum):
    """Whether the router or the user chose the model."""
    AUTO = "auto"
    MANUAL = "manual"


class RequestStatus(str, enum.Enum):
    """Outcome of a generation request."""
    SUCCESS = "success"
    FAILURE = "failure"


# ── Internal data transfer objects ──────────────────────────


class PromptDimensions(BaseModel):
    """
    Multi-dimensional prompt analysis (beyond a single category label).

    Derived deterministically from the prompt text and the predicted
    category by app.classifiers.dimensions.analyze_prompt, so every
    classifier (rule-based and ML) reports the same dimensions.
    """
    complexity: str = "low"                   # "low" | "medium" | "high"
    reasoning_required: bool = False
    coding_required: bool = False
    context_length: str = "short"             # "short" | "medium" | "long"
    required_accuracy: str = "medium"         # "low" | "medium" | "high"
    estimated_tokens: int = 0                 # chars / 4 heuristic


class ClassificationResult(BaseModel):
    """Output from any classifier (rule-based or ML)."""
    category: TaskCategory
    confidence: float | None = None          # 0.0–1.0; None for rule-based
    rationale: str = ""                       # Human-readable explanation
    classifier_version: str = "rule_v1"      # e.g. "rule_v1", "ml_logreg_v1"
    dimensions: PromptDimensions | None = None  # filled in by the orchestrator


class RouteDecision(BaseModel):
    """Output from the routing engine."""
    provider: str                             # "openai" (primary cloud) or "groq"
    model: str                                # e.g. "qwen/qwen4-35b-a3b"
    reason: str                               # Why this target was chosen
    is_automatic: bool = True                 # False when user manually selected


class ProviderResponse(BaseModel):
    """Normalized output from any LLM provider."""
    text: str
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


# ── API request / response schemas ──────────────────────────


class RouteRequest(BaseModel):
    """POST /route — incoming user request."""
    prompt: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="The user's prompt to route and generate a response for.",
    )
    mode: RoutingMode = Field(
        default=RoutingMode.AUTO,
        description="'auto' lets the router decide; 'manual' uses the specified provider/model.",
    )
    provider: str | None = Field(
        default=None,
        description="Required when mode is 'manual'. E.g. 'openai' (primary cloud endpoint) or 'groq'.",
    )
    model: str | None = Field(
        default=None,
        description="Optional model tag for manual mode; defaults to the provider's configured default.",
    )
    allow_fallback: bool = Field(
        default=True,
        description="Whether to try a fallback provider on failure.",
    )
    system_prompt: str | None = Field(
        default=None,
        max_length=4000,
        description="Optional system instruction forwarded to the selected provider.",
    )
    temperature: float = Field(
        default=0.2,
        ge=0.0,
        le=2.0,
        description="Sampling temperature.",
    )
    max_tokens: int = Field(
        default=512,
        ge=16,
        le=4096,
        description="Maximum generated tokens.",
    )
    top_p: float = Field(
        default=0.9,
        ge=0.0,
        le=1.0,
        description="Nucleus sampling probability mass.",
    )


class RouteResponse(BaseModel):
    """POST /route — full response returned to the user."""
    request_id: str
    category: TaskCategory
    classification_rationale: str
    classification_confidence: float | None = None
    classifier_version: str
    routing_mode: RoutingMode
    selected_provider: str
    selected_model: str
    routing_reason: str
    response_text: str
    latency_ms: float
    fallback_used: bool = False
    final_provider: str
    final_model: str
    status: RequestStatus
    input_tokens: int | None = None
    output_tokens: int | None = None
    error_type: str | None = None
    error_message: str | None = None
    temperature: float = 0.2
    max_tokens: int = 512
    top_p: float = 0.9
    # ── Decision-engine observability ──────────────────────
    dimensions: PromptDimensions | None = None
    escalation_used: bool = False             # quality-gate retry on a stronger model
    routing_overhead_ms: float | None = None  # time the router itself spent (classify + decide)
    # Expenditure at published list prices; None when tokens or prices are unknown.
    cost_usd: float | None = None             # actual: provider-reported tokens
    estimated_cost_usd: float | None = None   # pre-generation upper-bound estimate


class ModelInfo(BaseModel):
    """One entry in GET /models response."""
    provider: str
    model: str
    available: bool
    kind: str = "cloud"                       # cloud-only deployment; kept for schema compatibility
    configured: bool = True
    enabled: bool = True
    reachable: bool = False
    verification: str = "unverified"          # "chat_probe" | "credential_presence" | "not_configured"
    role: str = "cloud"
    tier: str | None = None                   # "fast" | "balanced" | "strong"
    is_default: bool = False
    context_window: int | None = None
    base_url: str | None = None
    detail: str = ""


class ModelsResponse(BaseModel):
    """GET /models — list of configured targets."""
    models: list[ModelInfo]
    checked_at: str | None = None


class DiscoveredModel(BaseModel):
    """One model returned by a provider's /models endpoint."""
    id: str
    owned_by: str | None = None
    created: int | None = None


class ProviderModelsResponse(BaseModel):
    """POST /models/discover — models visible to a caller-supplied API key.

    The response never contains the key itself. The key is used only for this
    discovery call (and later, if the browser sends it, for that request's
    generation) and is never persisted.
    """
    provider: str
    base_url: str
    count: int
    models: list[DiscoveredModel]
    validated: bool = False
    validation_detail: str | None = None


class HealthResponse(BaseModel):
    """GET /health."""
    status: str = "ok"
    version: str = "0.1.0"


class HistoryRecord(BaseModel):
    """One row from the request history."""
    id: str
    created_at: str
    category: str
    classifier_version: str
    routing_mode: str
    selected_provider: str
    selected_model: str
    final_provider: str
    final_model: str
    routing_reason: str
    latency_ms: float
    status: str
    fallback_used: bool
    error_type: str | None = None
    classification_confidence: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    prompt: str | None = None


class HistoryResponse(BaseModel):
    """GET /history."""
    records: list[HistoryRecord]
    total: int
    limit: int = 20
    offset: int = 0
    has_more: bool = False


class LatencySummary(BaseModel):
    """Latency statistics for one provider or model."""
    count: int = 0
    average_ms: float = 0.0
    median_ms: float = 0.0
    p90_ms: float = 0.0
    p95_ms: float = 0.0


class DailyMetrics(BaseModel):
    """One day of request activity."""
    date: str
    total: int = 0
    success: int = 0
    failure: int = 0
    fallback: int = 0
    average_latency_ms: float = 0.0


class AnalyticsResponse(BaseModel):
    """GET /analytics — aggregate metrics."""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    success_rate: float = 0.0
    average_latency_ms: float = 0.0
    median_latency_ms: float = 0.0
    latency_p50_ms: float = 0.0
    latency_p90_ms: float = 0.0
    latency_p95_ms: float = 0.0
    requests_by_category: dict[str, int] = Field(default_factory=dict)
    requests_by_model: dict[str, int] = Field(default_factory=dict)
    requests_by_provider: dict[str, int] = Field(default_factory=dict)
    fallback_count: int = 0
    fallback_rate: float = 0.0
    auto_vs_manual: dict[str, int] = Field(default_factory=dict)
    error_breakdown: dict[str, int] = Field(default_factory=dict)
    latency_by_provider: dict[str, LatencySummary] = Field(default_factory=dict)
    latency_by_model: dict[str, LatencySummary] = Field(default_factory=dict)
    requests_by_day: list[DailyMetrics] = Field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    last_request_at: str | None = None
    days: int = 30
    # ── Expenditure at published list prices ───────────────
    # "actual" uses provider-reported tokens; "estimated" uses a
    # pre-generation upper bound. The baseline reprices the SAME tokens at
    # the strongest configured target, so savings = what an always-strong
    # policy would have spent minus what routing actually spent. Values are
    # None when no row could be priced; pricing_complete=False means some
    # rows lacked token counts or a known price.
    actual_spend_usd: float | None = None
    estimated_spend_usd: float | None = None
    baseline_spend_usd: float | None = None
    savings_usd: float | None = None
    savings_pct: float | None = None
    spend_by_model: dict[str, float] = Field(default_factory=dict)
    pricing_complete: bool = True
    unpriced_requests: int = 0
    # ── Router overhead and escalation ─────────────────────
    router_avg_overhead_ms: float | None = None  # classify + decide, measured
    escalation_count: int = 0
    escalation_rate: float = 0.0


class ProviderInfo(BaseModel):
    """Safe runtime state of one configured cloud provider (no secrets)."""
    provider: str
    base_url: str
    configured: bool
    enabled: bool
    active: bool
    models: list[str] = Field(default_factory=list)
    default_model: str | None = None
    credential_env: str
    enabled_env: str
    models_env: str


class SystemInfoResponse(BaseModel):
    """GET /system/info — safe runtime configuration for the UI."""
    version: str
    api_host: str
    api_port: int
    request_timeout_seconds: int
    max_prompt_length: int
    default_classifier: str
    classifiers: list[str] = Field(default_factory=lambda: ["rule_based", "ml"])
    providers: list[ProviderInfo] = Field(default_factory=list)
    active_providers: list[str] = Field(default_factory=list)
    # Primary cloud provider convenience fields (historical UI/test contract).
    cloud_model: str
    cloud_base_url: str
    cloud_configured: bool
    cloud_enabled: bool
    cloud_active: bool
    cloud_provider: str | None
    store_prompts: bool
    default_temperature: float
    default_top_p: float
    default_max_tokens: int
    max_output_tokens: int
    analytics_default_days: int
    distinct_fallback_configured: bool
    database_path_configured: bool = True


class ExperimentFile(BaseModel):
    """One on-disk experiment report with provenance."""
    key: str
    available: bool
    relative_path: str
    generated_at: str | None = None
    report: dict[str, Any] | None = None
    error: str | None = None


class ExperimentsResponse(BaseModel):
    """GET /experiments — real report files, never fabricated values."""
    classification: ExperimentFile
    routing: ExperimentFile
    strategy: ExperimentFile
    dataset_size: int | None = None


class ErrorResponse(BaseModel):
    """Standard error envelope — no secrets, no stack traces."""
    error: str
    detail: str = ""
    request_id: str | None = None
