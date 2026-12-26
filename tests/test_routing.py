"""
Unit tests for the cloud-only Routing Engine (legacy policy + manual path).
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from app.config import settings
from app.router import RoutingEngine
from app.router.model_registry import build_registry, cheapest_profile, strongest_profile
from app.schemas import RoutingMode, TaskCategory


def _both_providers():
    """Context manager stack activating both cloud providers with fake keys."""
    from contextlib import ExitStack

    stack = ExitStack()
    stack.enter_context(patch.object(settings, "CLOUD_ENABLED", True))
    stack.enter_context(patch.object(settings, "CLOUD_API_KEY", "nvapi-test-key"))
    stack.enter_context(patch.object(settings, "GROQ_ENABLED", True))
    stack.enter_context(patch.object(settings, "GROQ_API_KEY", "gsk-test-key"))
    return stack


class TestRoutingEngine:
    def setup_method(self):
        self.router = RoutingEngine()

    def test_auto_without_active_providers_is_a_clear_error(self):
        for category in TaskCategory:
            with pytest.raises(ValueError) as excinfo:
                self.router.decide(category, mode=RoutingMode.AUTO)
            message = str(excinfo.value)
            assert "No active cloud model targets" in message
            assert "CLOUD_ENABLED" in message and "GROQ_ENABLED" in message

    def test_automatic_routing_coding_prefers_strongest(self):
        with _both_providers():
            decision, fallback = self.router.decide(TaskCategory.CODING, mode=RoutingMode.AUTO)
            assert decision.is_automatic is True
            assert decision.provider in ("openai", "groq")
            assert "coding" in decision.reason.lower()
            assert fallback is not None
            assert (fallback.provider, fallback.model) != (
                decision.provider,
                decision.model,
            )
            profiles = build_registry()
            assert any(p.key == f"{decision.provider}:{decision.model}" for p in profiles)
            assert any(p.key == f"{fallback.provider}:{fallback.model}" for p in profiles)
            strongest = strongest_profile(profiles)
            assert decision.model == strongest.model

    def test_automatic_routing_general_uses_cheapest_priced_target(self):
        with _both_providers():
            decision, fallback = self.router.decide(TaskCategory.GENERAL, mode=RoutingMode.AUTO)
            assert decision.is_automatic is True
            cheapest = cheapest_profile(build_registry())
            assert decision.provider == cheapest.provider
            assert decision.model == cheapest.model
            assert fallback is not None
            assert fallback.provider != decision.provider

    def test_inactive_provider_is_never_routed(self):
        with (
            patch.object(settings, "CLOUD_ENABLED", True),
            patch.object(settings, "CLOUD_API_KEY", "nvapi-test-key"),
            patch.object(settings, "GROQ_ENABLED", False),
            patch.object(settings, "GROQ_API_KEY", "gsk-test-key"),
        ):
            for category in TaskCategory:
                decision, fallback = self.router.decide(category, mode=RoutingMode.AUTO)
                assert decision.provider == "openai"
                assert fallback is None or fallback.provider == "openai"

    def test_manual_override_accepts_any_supported_provider_and_custom_model(self):
        decision, fallback = self.router.decide(
            TaskCategory.CODING,
            mode=RoutingMode.MANUAL,
            manual_provider="openai",
            manual_model="custom-coder",
        )
        assert decision.is_automatic is False
        assert decision.provider == "openai"
        assert decision.model == "custom-coder"
        assert "manually" in decision.reason
        assert fallback is None or (fallback.provider, fallback.model) != (
            "openai",
            "custom-coder",
        )

    def test_manual_groq_defaults_to_configured_default_model(self):
        decision, _ = self.router.decide(
            TaskCategory.GENERAL,
            mode=RoutingMode.MANUAL,
            manual_provider="groq",
        )
        assert decision.provider == "groq"
        assert decision.model == settings.provider_default_model("groq")

    def test_manual_unsupported_provider_raises(self):
        with pytest.raises(ValueError) as excinfo:
            self.router.decide(
                TaskCategory.GENERAL,
                mode=RoutingMode.MANUAL,
                manual_provider="ollama",
                manual_model="qwen3.5:4b",
            )
        assert "Unsupported provider" in str(excinfo.value)

    def test_manual_mode_missing_provider_raises(self):
        with pytest.raises(ValueError):
            self.router.decide(TaskCategory.GENERAL, mode=RoutingMode.MANUAL, manual_provider=None)
