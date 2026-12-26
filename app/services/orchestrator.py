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
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone

from app.classifiers import BaseClassifier, get_classifier
from app.classifiers.dimensions import analyze_prompt
from app.config import settings
from app.providers import OpenAIProvider
from app.router import FallbackManager, RoutingEngine, Target
from app.router.decision_engine import DecisionEngine, EngineDecision
from app.router.model_registry import build_profile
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

    @staticmethod
    def _probe_model(provider_name: str, model_name: str) -> tuple[bool, str]:
        """Run a one-token chat probe; never raise into the listing endpoint."""
        try:
            provider = OpenAIProvider(provider_name=provider_name, model=model_name)
            return provider.check_model_access()
        except Exception as exc:  # pragma: no cover - defensive
            return False, f"Availability probe failed: {exc}"

    def list_available_models(self) -> list[ModelInfo]:
        """Check every configured provider model and report honest availability.

        Availability means: the provider key is present, the provider is
        explicitly enabled, and a one-token chat probe succeeded for that
        model. Some catalogs list models that the account cannot call, so a
        catalog listing alone is never treated as proof of availability.
        Probes run in parallel and their results are not cached here because
        this endpoint is the operator-facing live check.
        """
        targets: list[tuple[str, str]] = []
        for provider_name in settings.provider_names:
            for model_name in settings.provider_models(provider_name):
                targets.append((provider_name, model_name))

        probe_targets = [
            (provider_name, model_name)
            for provider_name, model_name in targets
            if settings.provider_configured(provider_name)
        ]
        probe_results: dict[tuple[str, str], tuple[bool, str]] = {}
        if probe_targets:
            workers = min(8, len(probe_targets))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(lambda pair: self._probe_model(*pair), probe_targets))
            probe_results = dict(zip(probe_targets, results))

        models: list[ModelInfo] = []
        for provider_name, model_name in targets:
            configured = settings.provider_configured(provider_name)
            enabled = settings.provider_enabled(provider_name)
            probe_ok, probe_detail = probe_results.get(
                (provider_name, model_name),
                (False, ""),
            )
            env_key = settings.provider_credential_env(provider_name)
            enabled_env = settings.provider_enabled_env(provider_name)

            if not configured:
                detail = f"{env_key} is not configured."
            elif not enabled:
                if probe_ok:
                    detail = (
                        "Key is configured and the chat probe succeeded, but routing "
                        f"is disabled ({enabled_env}=false). Enable it only after "
                        "confirming model access and account credit."
                    )
                else:
                    detail = (
                        "Key is configured, but routing is disabled "
                        f"({enabled_env}=false). Probe: {probe_detail}"
                    )
            elif probe_ok:
                detail = f"Provider enabled. {probe_detail}"
            else:
                detail = f"Provider enabled, but the chat probe failed: {probe_detail}"

            profile = build_profile(provider_name, model_name)
            models.append(
                ModelInfo(
                    provider=provider_name,
                    model=model_name,
                    available=configured and enabled and probe_ok,
                    kind="cloud",
                    configured=configured,
                    enabled=enabled,
                    reachable=probe_ok,
                    verification=(
                        "chat_probe"
                        if probe_ok
                        else ("credential_presence" if configured else "not_configured")
                    ),
                    role="cloud",
                    tier=profile.tier,
                    is_default=model_name == settings.provider_default_model(provider_name),
                    context_window=None,
                    base_url=settings.provider_base_url(provider_name),
                    detail=detail,
                )
            )

        return models

    def discover_models(
        self, api_key: str, provider: str = "openai"
    ) -> ModelDiscoveryResult:
        """List models for a caller-supplied key and verify the key itself.

        The catalog request is read-only. Because some providers expose the
        catalog anonymously, a one-token chat probe confirms the key is real
        before the UI presents the models as usable. The key is never stored
        or echoed back.
        """
        provider_name = settings.normalize_provider(provider)
        client = OpenAIProvider(
            provider_name=provider_name, api_key=api_key, byok=True
        )
        models = client.discover_models()
        model_ids = [str(entry["id"]) for entry in models if entry.get("id")]
        validated, detail = client.verify_api_key(api_key, model_ids)
        return ModelDiscoveryResult(
            models=models,
            validated=validated,
            detail=detail,
        )

    def process(
        self,
        request: RouteRequest,
        provider_api_key: str | None = None,
        byok_provider: str | None = None,
    ) -> RouteResponse:
        """
        Execute the full routing and generation pipeline.

        ``provider_api_key`` is an optional per-request BYOK credential that
        belongs to ``byok_provider`` (defaults to the primary provider id
        ``"openai"`` for backward compatibility). The key is sent only to
        targets belonging to that provider during this request, including the
        bounded fallback and quality retry, and is never persisted.
        """
        request_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        if provider_api_key and not byok_provider:
            byok_provider = "openai"
        scope = (
            settings.normalize_provider(byok_provider)
            if provider_api_key and byok_provider
            else None
        )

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
            byok_provider=scope,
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
            byok_provider=scope,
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
                    byok_provider=scope,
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
