"""
Unit tests for Routing Engine.
"""

from __future__ import annotations

import pytest

from app.router import RoutingEngine, RoutingPolicy, Target
from app.schemas import RoutingMode, TaskCategory


class TestRoutingEngine:
    def setup_method(self):
        self.router = RoutingEngine()

    def test_automatic_routing_coding(self):
        decision, fallback = self.router.decide(TaskCategory.CODING, mode=RoutingMode.AUTO)
        assert decision.is_automatic is True
        assert decision.provider in ("ollama", "gemini", "openai")
        assert "coding" in decision.reason.lower()
        assert fallback is None or (fallback.provider, fallback.model) != (decision.provider, decision.model)

    def test_automatic_routing_general(self):
        decision, fallback = self.router.decide(TaskCategory.GENERAL, mode=RoutingMode.AUTO)
        assert decision.is_automatic is True
        assert decision.provider == "ollama"
        assert fallback is None or (fallback.provider, fallback.model) != (decision.provider, decision.model)

    def test_inactive_cloud_is_never_used_as_fallback(self):
        from app.config import settings

        if settings.cloud_active:
            pytest.skip("A cloud provider is active in this environment")

        for category in TaskCategory:
            _, fallback = self.router.decide(category, mode=RoutingMode.AUTO)
            assert fallback is None or fallback.provider not in ("gemini", "openai")

    def test_manual_override(self):
        decision, fallback = self.router.decide(
            TaskCategory.CODING,
            mode=RoutingMode.MANUAL,
            manual_provider="ollama",
            manual_model="custom-coder",
        )
        assert decision.is_automatic is False
        assert decision.provider == "ollama"
        assert decision.model == "custom-coder"
        assert "manually" in decision.reason

    def test_manual_mode_missing_provider_raises(self):
        with pytest.raises(ValueError):
            self.router.decide(TaskCategory.GENERAL, mode=RoutingMode.MANUAL, manual_provider=None)
