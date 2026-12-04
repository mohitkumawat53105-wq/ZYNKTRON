"""
Routing Decision Engine.

Maps predicted task categories to the optimal LLM provider and model.
Supports both automatic intelligent routing and manual user override.
Adapts routing dynamically based on available credentials (e.g. Gemini key).
"""

from __future__ import annotations

from typing import NamedTuple

from app.config import settings
from app.schemas import RouteDecision, RoutingMode, TaskCategory


class Target(NamedTuple):
    provider: str
    model: str


class RoutingPolicy:
    """Configurable category-to-model mapping."""

    def __init__(self):
        # Local defaults
        local_general = Target(provider="ollama", model=settings.OLLAMA_MODEL)
        local_coding = Target(provider="ollama", model=settings.OLLAMA_CODING_MODEL or settings.OLLAMA_MODEL)

        # Cloud defaults (only when a key is present AND cloud routing is enabled).
        # settings.cloud_provider resolves Gemini vs the OpenAI-compatible target.
        cloud_provider = settings.cloud_provider
        cloud_target = (
            Target(provider=cloud_provider, model=settings.cloud_model)
            if cloud_provider and settings.cloud_model
            else None
        )
        has_cloud = cloud_target is not None
        local_fallback = local_coding if local_coding != local_general else None

        # Policy definition:
        # Category -> (Primary Target, Fallback Target)
        # A fallback is only declared when it is genuinely distinct and usable.
        # Otherwise the request fails honestly instead of retrying a disabled target.
        self.rules: dict[TaskCategory, tuple[Target, Target | None]] = {
            # Coding: specialize with coding model (or active cloud target if available)
            TaskCategory.CODING: (
                cloud_target if has_cloud else local_coding,
                local_coding if has_cloud else local_fallback,
            ),
            # Math: prefers high-precision reasoning (cloud primary if available, else local)
            TaskCategory.MATH: (
                cloud_target if has_cloud else local_general,
                local_general if has_cloud else None,
            ),
            # Complex reasoning: cloud model if available, else local
            TaskCategory.REASONING: (
                cloud_target if has_cloud else local_general,
                local_general if has_cloud else None,
            ),
            # Summarization: fast local execution
            TaskCategory.SUMMARIZATION: (
                local_general,
                cloud_target if has_cloud else local_fallback,
            ),
            # General: fast local execution
            TaskCategory.GENERAL: (
                local_general,
                cloud_target if has_cloud else local_fallback,
            ),
            # Unknown / low confidence: default to general local
            TaskCategory.UNKNOWN: (
                local_general,
                cloud_target if has_cloud else local_fallback,
            ),
        }

    def get_targets(self, category: TaskCategory) -> tuple[Target, Target | None]:
        cloud_provider = settings.cloud_provider
        cloud_target = (
            Target(provider=cloud_provider, model=settings.cloud_model)
            if cloud_provider and settings.cloud_model
            else None
        )
        return self.rules.get(
            category,
            (
                Target(provider="ollama", model=settings.OLLAMA_MODEL),
                cloud_target,
            ),
        )


class RoutingEngine:
    """Executes model selection based on policy or manual override."""

    def __init__(self, policy: RoutingPolicy | None = None):
        self.policy = policy or RoutingPolicy()

    def decide(
        self,
        category: TaskCategory,
        *,
        mode: RoutingMode = RoutingMode.AUTO,
        manual_provider: str | None = None,
        manual_model: str | None = None,
    ) -> tuple[RouteDecision, Target | None]:
        """
        Determine the primary routing decision and fallback target.

        Returns:
            (RouteDecision, fallback_target)
        """
        if mode == RoutingMode.MANUAL:
            if not manual_provider:
                raise ValueError("Manual routing mode requires 'provider'.")
            provider = manual_provider.strip().lower()
            model = manual_model.strip() if manual_model else settings.default_model_for(provider)

            # In manual mode, fallback to a genuinely distinct, configured target.
            if provider == "ollama":
                cloud_provider = settings.cloud_provider
                if cloud_provider and settings.cloud_model:
                    fallback = Target(provider=cloud_provider, model=settings.cloud_model)
                elif settings.OLLAMA_CODING_MODEL and settings.OLLAMA_CODING_MODEL != model:
                    fallback = Target(provider="ollama", model=settings.OLLAMA_CODING_MODEL)
                else:
                    fallback = None
            else:
                fallback = Target(provider="ollama", model=settings.OLLAMA_MODEL)

            decision = RouteDecision(
                provider=provider,
                model=model,
                reason=f"User manually selected {provider} with model '{model}'.",
                is_automatic=False,
            )
            return decision, fallback

        # Automatic mode
        primary, fallback = self.policy.get_targets(category)

        reason = (
            f"Automatically routed '{category.value}' task to preferred target "
            f"{primary.provider}:{primary.model} based on capability rules."
        )

        decision = RouteDecision(
            provider=primary.provider,
            model=primary.model,
            reason=reason,
            is_automatic=True,
        )

        return decision, fallback
