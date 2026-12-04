"""
End-to-End Orchestrator Service.

Coordinates:
Validation -> Classification -> Routing Decision -> Fallback Execution -> Database Logging -> Response Assembly
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.classifiers import BaseClassifier, get_classifier
from app.config import settings
from app.router import FallbackManager, RoutingEngine, Target
from app.schemas import (
    ClassificationResult,
    ModelInfo,
    RequestStatus,
    RouteDecision,
    RouteRequest,
    RouteResponse,
)
from app.storage.database import DatabaseRepository, db_repository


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

    def list_available_models(self) -> list[ModelInfo]:
        """Check configured targets and report honest availability details."""
        from app.providers import GeminiProvider, OllamaProvider, OpenAIProvider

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

        # ── Gemini cloud model ──────────────────────────────
        gemini = GeminiProvider(model=settings.GEMINI_MODEL)
        configured = settings.gemini_available
        enabled = settings.GEMINI_ENABLED
        metadata_ok = False
        detail = "Gemini API key is not configured."

        if configured:
            metadata_ok, metadata_detail = gemini.check_model_access()
            if not enabled:
                detail = (
                    "API key is configured, but cloud routing is disabled "
                    "(GEMINI_ENABLED=false). Enable it only after confirming billing/quota."
                )
            elif metadata_ok:
                detail = f"Cloud routing enabled. {metadata_detail}"
            else:
                detail = f"Cloud routing enabled, but model metadata failed: {metadata_detail}"

        models.append(
            ModelInfo(
                provider="gemini",
                model=settings.GEMINI_MODEL,
                available=configured and enabled and metadata_ok,
                kind="cloud",
                configured=configured,
                enabled=enabled,
                reachable=metadata_ok,
                verification="model_metadata" if metadata_ok else "credential_presence",
                role="cloud",
                is_default=False,
                context_window=None,
                base_url=None,
                detail=detail,
            )
        )

        # ── OpenAI-compatible cloud model ───────────────────
        openai = OpenAIProvider(model=settings.OPENAI_MODEL)
        oa_configured = settings.openai_available
        oa_enabled = settings.OPENAI_ENABLED
        oa_metadata_ok = False
        oa_detail = "OpenAI-compatible API key is not configured."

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

    def process(self, request: RouteRequest) -> RouteResponse:
        """
        Execute the full routing and generation pipeline.
        """
        request_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()

        # 1. Classification
        classification = self.classifier.classify(request.prompt)

        # 2. Routing Decision
        decision, fallback_target = self.router.decide(
            category=classification.category,
            mode=request.mode,
            manual_provider=request.provider,
            manual_model=request.model,
        )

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
        )

        # 4. Extract token counts and text
        resp_text = outcome.response.text if outcome.response else (outcome.error_message or "Execution failed.")
        input_tokens = outcome.response.input_tokens if outcome.response else None
        output_tokens = outcome.response.output_tokens if outcome.response else None

        # 5. Persist to SQLite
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
        }
        self.db.save_request(log_entry)

        # 6. Assemble API Response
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
        )


# Singleton instance
orchestrator = Orchestrator()
