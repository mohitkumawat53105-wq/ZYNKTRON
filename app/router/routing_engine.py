"""
Routing Decision Engine.

Maps predicted task categories to cloud provider/model targets for the
legacy policy path and manual overrides. Automatic requests use the
multi-dimensional DecisionEngine; this module provides the manual override
path and the compatibility policy surface.

Cloud-only: every target is an OpenAI-compatible cloud provider
("openai" for the primary endpoint, "groq" for Groq).
"""

from __future__ import annotations

from typing import NamedTuple

from app.config import settings
from app.router.model_registry import (
    ModelProfile,
    build_registry,
    cheapest_profile,
    strongest_profile,
)
from app.schemas import RouteDecision, RoutingMode, TaskCategory

_STRONG_TASK_CATEGORIES = {
    TaskCategory.CODING,
    TaskCategory.MATH,
    TaskCategory.REASONING,
}


class Target(NamedTuple):
    provider: str
    model: str


def _strongest_for_category(profiles: list[ModelProfile], category: TaskCategory) -> ModelProfile:
    return max(
        profiles,
        key=lambda p: (p.capability_for(category), p.avg_capability),
    )


class RoutingPolicy:
    """Configurable category-to-model mapping over active cloud targets."""

    def get_targets(self, category: TaskCategory) -> tuple[Target, Target | None]:
        profiles = build_registry()
        if not profiles:
            raise ValueError(
                "No active cloud model targets are configured. Set a provider "
                "API key and enable it (CLOUD_ENABLED=true or GROQ_ENABLED=true), "
                "or use manual mode with a BYOK key."
            )

        if category in _STRONG_TASK_CATEGORIES:
            primary_profile = _strongest_for_category(profiles, category)
        else:
            primary_profile = cheapest_profile(profiles) or _strongest_for_category(
                profiles, category
            )

        primary = Target(provider=primary_profile.provider, model=primary_profile.model)
        distinct = [p for p in profiles if p.key != primary_profile.key]
        if not distinct:
            return primary, None
        fallback_profile = strongest_profile(distinct)
        assert fallback_profile is not None
        return primary, Target(provider=fallback_profile.provider, model=fallback_profile.model)


class RoutingEngine:
    """Executes model selection based on policy or manual override."""

    def __init__(self, policy: RoutingPolicy | None = None):
        self.policy = policy or RoutingPolicy()

    @staticmethod
    def _manual_fallback(provider: str, model: str) -> Target | None:
        """Pick a distinct fallback for a manual selection.

        Priority: an active target on another provider (survives a full
        provider outage), then another active target on the same provider,
        then another configured model on the same provider (BYOK use).
        """
        selected_key = f"{provider}:{model}"
        profiles = build_registry()

        cross_provider = [
            p for p in profiles if p.provider != provider and p.key != selected_key
        ]
        if cross_provider:
            chosen = strongest_profile(cross_provider)
            assert chosen is not None
            return Target(provider=chosen.provider, model=chosen.model)

        same_provider_active = [
            p for p in profiles if p.provider == provider and p.key != selected_key
        ]
        if same_provider_active:
            chosen = strongest_profile(same_provider_active)
            assert chosen is not None
            return Target(provider=chosen.provider, model=chosen.model)

        alternates = [m for m in settings.provider_models(provider) if m != model]
        if alternates:
            # Prefer the configured default (last item) unless it was selected.
            return Target(provider=provider, model=alternates[-1])
        return None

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
            provider = settings.normalize_provider(manual_provider)
            model = (
                manual_model.strip()
                if manual_model and manual_model.strip()
                else settings.default_model_for(provider)
            )
            fallback = self._manual_fallback(provider, model)
            decision = RouteDecision(
                provider=provider,
                model=model,
                reason=f"User manually selected {provider} with model '{model}'.",
                is_automatic=False,
            )
            return decision, fallback

        # Automatic legacy policy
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
