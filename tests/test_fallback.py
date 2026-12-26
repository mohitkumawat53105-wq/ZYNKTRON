"""
Unit tests for Fallback Manager, including per-provider BYOK scoping.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.providers import (
    ProviderAuthenticationError,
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
            provider="openai",
            model="qwen/qwen4-35b-a3b",
        )
        mock_get_provider.return_value = mock_provider

        primary = Target("openai", "qwen/qwen4-35b-a3b")
        fallback = Target("groq", "openai/gpt-oss-120b")

        outcome = FallbackManager.execute(primary, fallback, "Hello")

        assert outcome.status == RequestStatus.SUCCESS
        assert outcome.fallback_used is False
        assert outcome.final_provider == "openai"
        assert outcome.response.text == "Primary answer"

    @patch("app.router.fallback.get_provider")
    def test_primary_fails_eligible_fallback_succeeds(self, mock_get_provider):
        mock_primary = MagicMock()
        mock_primary.generate.side_effect = ProviderUnavailable("Service unreachable")

        mock_fallback = MagicMock()
        mock_fallback.generate.return_value = ProviderResponse(
            text="Fallback answer",
            provider="groq",
            model="openai/gpt-oss-120b",
        )

        def side_effect(provider, model, **kwargs):
            return mock_primary if provider == "openai" else mock_fallback

        mock_get_provider.side_effect = side_effect

        primary = Target("openai", "qwen/qwen4-35b-a3b")
        fallback = Target("groq", "openai/gpt-oss-120b")

        outcome = FallbackManager.execute(primary, fallback, "Hello", allow_fallback=True)

        assert outcome.status == RequestStatus.SUCCESS
        assert outcome.fallback_used is True
        assert outcome.final_provider == "groq"
        assert outcome.response.text == "Fallback answer"
        assert outcome.error_type == "ProviderUnavailable"

    @patch("app.router.fallback.get_provider")
    def test_ineligible_error_never_retries(self, mock_get_provider):
        mock_primary = MagicMock()
        mock_primary.generate.side_effect = ProviderAuthenticationError("Invalid API key")

        mock_fallback = MagicMock()
        mock_get_provider.return_value = mock_primary

        primary = Target("openai", "qwen/qwen4-35b-a3b")
        fallback = Target("groq", "openai/gpt-oss-120b")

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

        def side_effect(provider, model, **kwargs):
            return mock_primary if provider == "openai" else mock_fallback

        mock_get_provider.side_effect = side_effect

        primary = Target("openai", "qwen/qwen4-35b-a3b")
        fallback = Target("groq", "openai/gpt-oss-120b")

        outcome = FallbackManager.execute(primary, fallback, "Hello", allow_fallback=True)

        assert outcome.status == RequestStatus.FAILURE
        assert outcome.fallback_used is True
        assert "Primary" in outcome.error_message
        assert "Fallback" in outcome.error_message

    @patch("app.router.fallback.get_provider")
    def test_byok_key_is_forwarded_only_to_its_owning_provider(self, mock_get_provider):
        from app.config import settings

        calls: list[tuple[str, str, dict]] = []

        def side_effect(provider, model, **kwargs):
            calls.append((provider, model, kwargs))
            provider_mock = MagicMock()
            if provider == "openai":
                provider_mock.generate.side_effect = ProviderUnavailable("down")
            else:
                provider_mock.generate.return_value = ProviderResponse(
                    text="Groq server-key answer",
                    provider="groq",
                    model=model,
                )
            return provider_mock

        mock_get_provider.side_effect = side_effect

        primary = Target("openai", "qwen/qwen4-35b-a3b")
        fallback = Target("groq", "openai/gpt-oss-120b")

        with patch.object(settings, "GROQ_ENABLED", True):
            outcome = FallbackManager.execute(
                primary,
                fallback,
                "Hello",
                provider_api_key="nvapi-user-key",
                byok_provider="openai",
            )

        assert outcome.status == RequestStatus.SUCCESS
        assert outcome.final_provider == "groq"
        primary_call, fallback_call = calls
        # Primary is owned by the BYOK provider -> key forwarded.
        assert primary_call[0] == "openai"
        assert primary_call[2].get("api_key") == "nvapi-user-key"
        # Fallback belongs to another provider -> server credentials only.
        assert fallback_call[0] == "groq"
        assert "api_key" not in fallback_call[2]

    @patch("app.router.fallback.get_provider")
    def test_groq_byok_is_not_leaked_to_openai_fallback(self, mock_get_provider):
        calls: list[tuple[str, str, dict]] = []

        def side_effect(provider, model, **kwargs):
            calls.append((provider, model, kwargs))
            provider_mock = MagicMock()
            if provider == "groq":
                provider_mock.generate.side_effect = ProviderUnavailable("groq down")
            else:
                provider_mock.generate.return_value = ProviderResponse(
                    text="OpenAI server-key answer",
                    provider="openai",
                    model=model,
                )
            return provider_mock

        mock_get_provider.side_effect = side_effect

        outcome = FallbackManager.execute(
            Target("groq", "openai/gpt-oss-20b"),
            Target("openai", "qwen/qwen4-35b-a3b"),
            "Hello",
            provider_api_key="gsk-user-key",
            byok_provider="groq",
        )

        assert outcome.status == RequestStatus.SUCCESS
        assert outcome.final_provider == "openai"
        groq_call, openai_call = calls
        assert groq_call[2].get("api_key") == "gsk-user-key"
        assert "api_key" not in openai_call[2]

    @patch("app.router.fallback.get_provider")
    def test_byok_without_provider_defaults_to_openai_scope(self, mock_get_provider):
        calls: list[tuple[str, str, dict]] = []

        def side_effect(provider, model, **kwargs):
            calls.append((provider, model, kwargs))
            provider_mock = MagicMock()
            if provider == "openai":
                provider_mock.generate.side_effect = ProviderUnavailable("down")
            else:
                provider_mock.generate.return_value = ProviderResponse(
                    text="ok", provider="groq", model=model
                )
            return provider_mock

        mock_get_provider.side_effect = side_effect

        FallbackManager.execute(
            Target("openai", "qwen/qwen4-35b-a3b"),
            Target("groq", "openai/gpt-oss-20b"),
            "Hello",
            provider_api_key="nvapi-user-key",
        )
        assert calls[0][2].get("api_key") == "nvapi-user-key"
        assert "api_key" not in calls[1][2]
