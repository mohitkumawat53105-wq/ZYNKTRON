"""
Unit tests for Fallback Manager.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch
import pytest

from app.providers import (
    ProviderAuthenticationError,
    ProviderBadRequest,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.router import FallbackManager, Target
from app.schemas import ProviderResponse, RequestStatus


class TestFallbackManager:
    @patch("app.router.fallback.get_provider")
    def test_primary_success_no_fallback(self, mock_get_provider):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = ProviderResponse(
            text="Primary answer",
            provider="ollama",
            model="qwen3.5:4b",
        )
        mock_get_provider.return_value = mock_provider

        primary = Target("ollama", "qwen3.5:4b")
        fallback = Target("openai", "z-ai/glm-5.3-flash")

        outcome = FallbackManager.execute(primary, fallback, "Hello")

        assert outcome.status == RequestStatus.SUCCESS
        assert outcome.fallback_used is False
        assert outcome.final_provider == "ollama"
        assert outcome.response.text == "Primary answer"

    @patch("app.router.fallback.get_provider")
    def test_primary_fails_eligible_fallback_succeeds(self, mock_get_provider):
        mock_primary = MagicMock()
        mock_primary.generate.side_effect = ProviderUnavailable("Service unreachable")

        mock_fallback = MagicMock()
        mock_fallback.generate.return_value = ProviderResponse(
            text="Fallback answer",
            provider="openai",
            model="z-ai/glm-5.3-flash",
        )

        def side_effect(provider, model):
            return mock_primary if provider == "ollama" else mock_fallback

        mock_get_provider.side_effect = side_effect

        primary = Target("ollama", "qwen3.5:4b")
        fallback = Target("openai", "z-ai/glm-5.3-flash")

        outcome = FallbackManager.execute(primary, fallback, "Hello", allow_fallback=True)

        assert outcome.status == RequestStatus.SUCCESS
        assert outcome.fallback_used is True
        assert outcome.final_provider == "openai"
        assert outcome.response.text == "Fallback answer"
        assert outcome.error_type == "ProviderUnavailable"

    @patch("app.router.fallback.get_provider")
    def test_ineligible_error_never_retries(self, mock_get_provider):
        mock_primary = MagicMock()
        mock_primary.generate.side_effect = ProviderAuthenticationError("Invalid API key")

        mock_fallback = MagicMock()
        mock_get_provider.return_value = mock_primary

        primary = Target("openai", "z-ai/glm-5.3-flash")
        fallback = Target("ollama", "qwen3.5:4b")

        outcome = FallbackManager.execute(primary, fallback, "Hello", allow_fallback=True)

        assert outcome.status == RequestStatus.FAILURE
        assert outcome.fallback_used is False
        assert outcome.error_type == "ProviderAuthenticationError"
        mock_fallback.generate.assert_not_called()

    @patch("app.router.fallback.get_provider")
    def test_both_fail_returns_clean_failure(self, mock_get_provider):
        mock_primary = MagicMock()
        mock_primary.generate.side_effect = ProviderUnavailable("Primary down")

        mock_fallback = MagicMock()
        mock_fallback.generate.side_effect = ProviderTimeout("Fallback timed out")

        def side_effect(provider, model):
            return mock_primary if provider == "ollama" else mock_fallback

        mock_get_provider.side_effect = side_effect

        primary = Target("ollama", "qwen3.5:4b")
        fallback = Target("openai", "z-ai/glm-5.3-flash")

        outcome = FallbackManager.execute(primary, fallback, "Hello", allow_fallback=True)

        assert outcome.status == RequestStatus.FAILURE
        assert outcome.fallback_used is True
        assert "Primary" in outcome.error_message
        assert "Fallback" in outcome.error_message
