"""
End-to-End Orchestrator Service.

Coordinates:
Validation -> Classification (category + multi-dimensional analysis) ->
Decision Engine (capability/cost/latency/availability scoring) ->
Fallback Execution -> Quality-gate Escalation -> Cost Accounting ->
Database Logging -> Response Assembly
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from app.classifiers import BaseClassifier, get_classifier
from app.classifiers.dimensions import analyze_prompt
from app.config import settings
from app.router import FallbackManager, RoutingEngine, Target
from app.router.decision_engine import DecisionEngine, EngineDecision
from app.schemas import (
    ModelInfo,
    RequestStatus,
    RouteDecision,
    RouteRequest,
    RouteResponse,
)
from app.services import costing
from app.services.quality import evaluate_quality_heuristic
from app.storage.database import DatabaseRepository, db_repository


@dataclass(frozen=True)
class ModelDiscoveryResult:
    """Provider catalog plus the result of a real key-verification probe."""

    models: list[dict]
    validated: bool
    detail: str


class Orchestrator:
    """Core pipeline coordinator."""

    def __init__(
        self,
        classifier: BaseClassifier | None = None,
        router: RoutingEngine | None = None,
        db: DatabaseRepository | None = None,
    ):
        self.classifier = classifier or get_classifier()
        self.router = router or RoutingEngine()
        self.db = db or db_repository
        # The decision engine scores capability, cost, latency, availability
        # and expected quality; manual mode still delegates to the legacy
        # routing engine so overrides behave exactly as before.
        self.decision_engine = DecisionEngine(legacy=self.router, db=self.db)

    def list_available_models(self) -> list[ModelInfo]:
        """Check configured targets and report honest availability details."""
        from app.providers import OllamaProvider, OpenAIProvider

        models: list[ModelInfo] = []

        # ── Ollama local models ─────────────────────────────
        ollama = OllamaProvider(model=settings.OLLAMA_MODEL)
        tags = ollama.list_models()
        server_reachable = tags is not None
        default_present = bool(tags and settings.OLLAMA_MODEL in tags)

        models.append(
            ModelInfo(
                provider="ollama",
                model=settings.OLLAMA_MODEL,
                available=server_reachable and default_present,
                kind="local",
                configured=True,
                enabled=True,
                reachable=server_reachable,
                verification="server_and_model" if default_present else "server_only",
                role="general",
                is_default=True,
                context_window=settings.OLLAMA_NUM_CTX,
                base_url=settings.OLLAMA_BASE_URL,
                detail=(
                    "Ollama server and model tag are reachable."
                    if default_present
                    else (
                        "Ollama server is reachable but the configured model tag is missing."
                        if server_reachable
                        else "Ollama server is unreachable."
                    )
                ),
            )
        )

        if settings.OLLAMA_CODING_MODEL and settings.OLLAMA_CODING_MODEL != settings.OLLAMA_MODEL:
            coding_present = bool(tags and settings.OLLAMA_CODING_MODEL in tags)
            models.append(
                ModelInfo(
                    provider="ollama",
                    model=settings.OLLAMA_CODING_MODEL,
                    available=server_reachable and coding_present,
                    kind="local",
                    configured=True,
                    enabled=True,
                    reachable=server_reachable,
                    verification="server_and_model" if coding_present else "server_only",
                    role="coding",
                    is_default=False,
                    context_window=settings.OLLAMA_NUM_CTX,
                    base_url=settings.OLLAMA_BASE_URL,
                    detail=(
                        "Ollama coding model tag is reachable."
                        if coding_present
                        else "Ollama coding model tag is not installed."
                    ),
                )
            )

        # ── NVIDIA NIM / OpenAI-compatible cloud model ──────
        openai = OpenAIProvider(model=settings.OPENAI_MODEL)
        oa_configured = settings.openai_available
        oa_enabled = settings.OPENAI_ENABLED
        oa_metadata_ok = False
        oa_detail = "NVIDIA NIM API key is not configured (OPENAI_API_KEY)."

        if oa_configured:
            oa_metadata_ok, oa_metadata_detail = openai.check_model_access()
            if not oa_enabled:
                oa_detail = (
                    "API key is configured, but cloud routing is disabled "
                    "(OPENAI_ENABLED=false). Enable it only after confirming "
                    "the model name and account credit."
                )
            elif oa_metadata_ok:
                oa_detail = f"Cloud routing enabled. {oa_metadata_detail}"
            else:
                oa_detail = f"Cloud routing enabled, but model metadata failed: {oa_metadata_detail}"

        models.append(
            ModelInfo(
                provider="openai",
                model=settings.OPENAI_MODEL,
                available=oa_configured and oa_enabled and oa_metadata_ok,
                kind="cloud",
                configured=oa_configured,
                enabled=oa_enabled,
                reachable=oa_metadata_ok,
                verification="model_metadata" if oa_metadata_ok else "credential_presence",
                role="cloud",
                is_default=False,
                context_window=None,
                base_url=settings.OPENAI_BASE_URL,
                detail=oa_detail,
            )
        )

        return models

    def discover_models(self, api_key: str) -> ModelDiscoveryResult:
        """List models for a caller-supplied key and verify the key itself.

        The catalog request is read-only. Because some providers expose the
        catalog anonymously, a one-token chat probe confirms the key is real
        before the UI presents the models as usable. The key is never stored
        or echoed back.
        """
        from app.providers import OpenAIProvider

        provider = OpenAIProvider(api_key=api_key)
        models = provider.discover_models()
        model_ids = [str(entry["id"]) for entry in models if entry.get("id")]
        validated, detail = provider.verify_api_key(api_key, model_ids)
        return ModelDiscoveryResult(
            models=models,
            validated=validated,
            detail=detail,
        )

    def process(self, request: RouteRequest, provider_api_key: str | None = None) -> RouteResponse:
        """
        Execute the full routing and generation pipeline.

        ``provider_api_key`` is an optional per-request BYOK credential. It is
        used only for cloud generation during this request (including the
        bounded fallback and quality retry) and is never persisted.
        """
        request_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()

        # 1. Classification + multi-dimensional analysis. The time spent
        #    here (and in step 2) is the router's OWN inference overhead,
        #    measured and reported so savings claims account for it.
        router_start = time.perf_counter()
        classification = self.classifier.classify(request.prompt)
        dimensions = analyze_prompt(request.prompt, classification)
        classification = classification.model_copy(update={"dimensions": dimensions})

        # 2. Decision: capability, cost, latency, availability, confidence.
        engine_decision: EngineDecision = self.decision_engine.decide(
            classification,
            dimensions,
            mode=request.mode,
            manual_provider=request.provider,
            manual_model=request.model,
            estimated_input_tokens=dimensions.estimated_tokens,
            max_tokens=request.max_tokens,
        )
        decision: RouteDecision = engine_decision.decision
        fallback_target = engine_decision.fallback
        routing_overhead_ms = round((time.perf_counter() - router_start) * 1000.0, 2)

        primary_target = Target(provider=decision.provider, model=decision.model)

        # 3. Execution with Bounded Fallback
        outcome = FallbackManager.execute(
            primary=primary_target,
            fallback=fallback_target,
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            top_p=request.top_p,
            allow_fallback=request.allow_fallback,
            provider_api_key=provider_api_key,
        )

        # 4. Quality gate: an inadequate answer from a cheaper target may
        #    escalate once to a stronger distinct target (bounded: never in
        #    addition to an infrastructure fallback, never when the caller
        #    disabled retries).
        escalation_used = False
        if (
            settings.QUALITY_ESCALATION_ENABLED
            and request.allow_fallback
            and not outcome.fallback_used
            and outcome.status == RequestStatus.SUCCESS
            and outcome.response is not None
            and engine_decision.escalation_target is not None
        ):
            stronger = engine_decision.escalation_target
            is_distinct = stronger != primary_target
            quality = evaluate_quality_heuristic(
                classification.category.value, outcome.response.text
            )
            if is_distinct and quality < settings.QUALITY_ESCALATION_MIN_SCORE:
                retry = FallbackManager.execute(
                    primary=stronger,
                    fallback=None,
                    prompt=request.prompt,
                    system_prompt=request.system_prompt,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    top_p=request.top_p,
                    allow_fallback=False,
                    provider_api_key=provider_api_key,
                )
                if retry.status == RequestStatus.SUCCESS and retry.response is not None:
                    # Keep the user's total wait honest: both attempts count.
                    outcome = retry._replace(
                        latency_ms=round(outcome.latency_ms + retry.latency_ms, 2),
                        escalation_used=True,
                    )
                    escalation_used = True
                    decision = decision.model_copy(
                        update={
                            "reason": (
                                f"{decision.reason}; quality gate scored the first answer "
                                f"{quality}/5 < {settings.QUALITY_ESCALATION_MIN_SCORE} "
                                f"-> escalated to {stronger.provider}:{stronger.model}"
                            )
                        }
                    )

        # 5. Extract token counts and text
        resp_text = outcome.response.text if outcome.response else (outcome.error_message or "Execution failed.")
        input_tokens = outcome.response.input_tokens if outcome.response else None
        output_tokens = outcome.response.output_tokens if outcome.response else None

        # 6. List-price cost accounting (None when tokens or prices unknown).
        succeeded = outcome.status == RequestStatus.SUCCESS
        cost_usd = (
            costing.actual_cost_usd(
                outcome.final_provider, outcome.final_model, input_tokens, output_tokens
            )
            if succeeded
            else None
        )
        estimated_usd = (
            costing.estimated_cost_usd(
                decision.provider, decision.model, request.prompt, request.max_tokens
            )
            if succeeded
            else None
        )
        baseline_usd = (
            costing.baseline_cost_usd(
                outcome.final_provider, outcome.final_model, input_tokens, output_tokens
            )
            if succeeded
            else None
        )

        # 7. Persist to SQLite
        log_entry = {
            "id": request_id,
            "created_at": created_at,
            "category": classification.category.value,
            "classifier_version": classification.classifier_version,
            "routing_mode": request.mode.value,
            "selected_provider": decision.provider,
            "selected_model": decision.model,
            "final_provider": outcome.final_provider,
            "final_model": outcome.final_model,
            "routing_reason": decision.reason,
            "latency_ms": outcome.latency_ms,
            "status": outcome.status.value,
            "fallback_used": outcome.fallback_used,
            "error_type": outcome.error_type,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "classification_confidence": classification.confidence,
            "prompt": request.prompt if settings.STORE_PROMPTS else None,
            "cost_usd": cost_usd,
            "estimated_cost_usd": estimated_usd,
            "baseline_cost_usd": baseline_usd,
            "routing_overhead_ms": routing_overhead_ms,
            "escalation_used": escalation_used,
        }
        self.db.save_request(log_entry)

        # 8. Assemble API Response
        return RouteResponse(
            request_id=request_id,
            category=classification.category,
            classification_rationale=classification.rationale,
            classification_confidence=classification.confidence,
            classifier_version=classification.classifier_version,
            routing_mode=request.mode,
            selected_provider=decision.provider,
            selected_model=decision.model,
            routing_reason=decision.reason,
            response_text=resp_text,
            latency_ms=outcome.latency_ms,
            fallback_used=outcome.fallback_used,
            final_provider=outcome.final_provider,
            final_model=outcome.final_model,
            status=outcome.status,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            error_type=outcome.error_type,
            error_message=outcome.error_message,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            top_p=request.top_p,
            dimensions=dimensions,
            escalation_used=escalation_used,
            routing_overhead_ms=routing_overhead_ms,
            cost_usd=cost_usd,
            estimated_cost_usd=estimated_usd,
        )


# Singleton instance
orchestrator = Orchestrator()
