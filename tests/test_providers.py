"""
Unit tests for Provider adapters and error normalization.

Both supported providers ("openai" primary cloud endpoint and "groq") share
the OpenAI-compatible adapter, but keep separate keys, endpoints, enable
switches, and model lists.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.config import settings
from app.providers import (
    FALLBACK_ELIGIBLE,
    FALLBACK_INELIGIBLE,
    OpenAIProvider,
    ProviderAuthenticationError,
    ProviderBadRequest,
    ProviderTimeout,
    ProviderUnavailable,
    get_provider,
)
from app.schemas import ProviderResponse


def _mock_response(status_code: int, payload: dict | None = None, text: str = "") -> MagicMock:
    response = MagicMock()
    response.status_code = status_code
    response.text = text
    response.json.return_value = payload or {}
    return response


class TestProviderFactory:
    """Test get_provider factory."""

    def test_get_openai_provider(self):
        p = get_provider("openai", "qwen/qwen4-35b-a3b")
        assert isinstance(p, OpenAIProvider)
        assert p.name == "openai"
        assert p.model_name == "qwen/qwen4-35b-a3b"

    @patch.object(settings, "GROQ_API_KEY", "gsk-test-key")
    def test_get_groq_provider(self):
        p = get_provider("groq", "openai/gpt-oss-20b")
        assert isinstance(p, OpenAIProvider)
        assert p.name == "groq"
        assert p.model_name == "openai/gpt-oss-20b"
        assert p.base_url == "https://api.groq.com/openai/v1"

    def test_get_unknown_provider_lists_supported(self):
        with pytest.raises(ValueError) as excinfo:
            get_provider("bedrock")
        message = str(excinfo.value)
        assert "openai" in message and "groq" in message
        assert "ollama" not in message


class TestOpenAIProvider:
    """Test OpenAI-compatible adapter and its opt-in gating."""

    def test_openai_properties(self):
        provider = OpenAIProvider(
            model="test-model",
            api_key="sk-test",
            base_url="https://example.com/v1/",
        )
        assert provider.name == "openai"
        assert provider.model_name == "test-model"
        assert provider.base_url == "https://example.com/v1"
        assert provider.is_available() is True

    @patch.object(settings, "GROQ_API_KEY", "gsk-test")
    def test_groq_properties_are_provider_aware(self):
        provider = OpenAIProvider(
            provider_name="groq",
            model="openai/gpt-oss-20b",
            base_url="https://api.groq.com/openai/v1/",
        )
        assert provider.name == "groq"
        assert provider.model_name == "openai/gpt-oss-20b"
        assert provider.base_url == "https://api.groq.com/openai/v1"
        assert provider.is_available() is True

    def test_openai_requires_key(self):
        provider = OpenAIProvider(model="test-model", api_key="")
        assert provider.is_available() is False
        with pytest.raises(ProviderAuthenticationError) as excinfo:
            provider.generate("Hi")
        assert "CLOUD_API_KEY" in str(excinfo.value)

    @patch.object(settings, "GROQ_API_KEY", "")
    def test_groq_missing_key_names_groq_env(self):
        provider = OpenAIProvider(provider_name="groq", model="openai/gpt-oss-20b")
        assert provider.is_available() is False
        with pytest.raises(ProviderAuthenticationError) as excinfo:
            provider.generate("Hi")
        assert "GROQ_API_KEY" in str(excinfo.value)

    @patch("app.providers.openai_provider.settings.CLOUD_ENABLED", True)
    @patch("httpx.Client.post")
    def test_openai_generate_success(self, mock_post):
        mock_post.return_value = _mock_response(
            200,
            {
                "choices": [{"message": {"content": "Hello from mock cloud"}}],
                "usage": {"prompt_tokens": 7, "completion_tokens": 11},
            },
        )

        provider = OpenAIProvider(model="test-model", api_key="sk-test")
        res = provider.generate("Hi")

        assert isinstance(res, ProviderResponse)
        assert res.text == "Hello from mock cloud"
        assert res.provider == "openai"
        assert res.model == "test-model"
        assert res.input_tokens == 7
        assert res.output_tokens == 11

    @patch.object(settings, "GROQ_API_KEY", "gsk-test")
    @patch.object(settings, "GROQ_ENABLED", True)
    @patch.object(settings, "CLOUD_API_KEY", "nvapi-test")
    @patch.object(settings, "CLOUD_ENABLED", True)
    @patch("httpx.Client.post")
    def test_groq_uses_own_key_and_endpoint(self, mock_post):
        mock_post.return_value = _mock_response(
            200,
            {
                "choices": [{"message": {"content": "Hello from Groq"}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 6},
            },
        )

        provider = OpenAIProvider(provider_name="groq", model="openai/gpt-oss-20b")
        res = provider.generate("Hi")

        assert res.provider == "groq"
        assert res.model == "openai/gpt-oss-20b"
        assert res.text == "Hello from Groq"
        url = mock_post.call_args.args[0]
        assert url == "https://api.groq.com/openai/v1/chat/completions"
        assert mock_post.call_args.kwargs["headers"]["Authorization"] == "Bearer gsk-test"

    @patch.object(settings, "GROQ_API_KEY", "gsk-test")
    @patch.object(settings, "GROQ_ENABLED", False)
    @patch("httpx.Client.post")
    def test_groq_disabled_is_never_called(self, mock_post):
        provider = OpenAIProvider(provider_name="groq", model="openai/gpt-oss-20b")
        with pytest.raises(ProviderUnavailable) as excinfo:
            provider.generate("Hi")
        assert "GROQ_ENABLED" in str(excinfo.value)
        mock_post.assert_not_called()

    @patch("app.providers.openai_provider.settings.CLOUD_ENABLED", False)
    @patch("httpx.Client.post")
    def test_openai_disabled_is_never_called(self, mock_post):
        provider = OpenAIProvider(model="test-model", api_key="sk-test")
        with pytest.raises(ProviderUnavailable) as excinfo:
            provider.generate("Hi")
        assert "CLOUD_ENABLED" in str(excinfo.value)
        mock_post.assert_not_called()

    @patch("app.providers.openai_provider.settings.CLOUD_ENABLED", True)
    @patch("httpx.Client.post")
    def test_openai_auth_error(self, mock_post):
        mock_post.return_value = _mock_response(401, text="invalid api key")

        provider = OpenAIProvider(model="test-model", api_key="sk-wrong")
        with pytest.raises(ProviderAuthenticationError):
            provider.generate("Hi")

    @patch("app.providers.openai_provider.settings.CLOUD_ENABLED", True)
    @patch("httpx.Client.post")
    def test_openai_unknown_model_is_bad_request(self, mock_post):
        mock_post.return_value = _mock_response(404, text="model not found")

        provider = OpenAIProvider(model="nope", api_key="sk-test")
        with pytest.raises(ProviderBadRequest):
            provider.generate("Hi")

    @patch.object(settings, "CLOUD_ENABLED", True)
    @patch("httpx.Client.post")
    def test_connect_error_is_fallback_eligible(self, mock_post):
        mock_post.side_effect = httpx.ConnectError("Connection refused")
        provider = OpenAIProvider(model="test-model", api_key="sk-test")

        with pytest.raises(ProviderUnavailable) as excinfo:
            provider.generate("Hi")
        assert "Cannot connect" in str(excinfo.value)
        assert issubclass(ProviderUnavailable, FALLBACK_ELIGIBLE)
        assert issubclass(ProviderAuthenticationError, FALLBACK_INELIGIBLE)

    @patch.object(settings, "CLOUD_ENABLED", True)
    @patch("httpx.Client.post")
    def test_timeout_is_fallback_eligible(self, mock_post):
        mock_post.side_effect = httpx.ReadTimeout("Timeout")
        provider = OpenAIProvider(model="test-model", api_key="sk-test")

        with pytest.raises(ProviderTimeout):
            provider.generate("Hi")
        assert issubclass(ProviderTimeout, FALLBACK_ELIGIBLE)

    # ── Deep model-access probe (chat completion, not just /models) ──

    @patch("httpx.Client.post")
    def test_check_model_access_uses_one_token_chat_probe(self, mock_post):
        mock_post.return_value = _mock_response(200, {"choices": []})

        provider = OpenAIProvider(
            model="qwen/qwen4-35b-a3b",
            api_key="nvapi-test",
            base_url="https://integrate.api.nvidia.com/v1",
        )
        ok, detail = provider.check_model_access()

        assert ok is True
        assert "qwen/qwen4-35b-a3b" in detail
        call = mock_post.call_args
        assert call.args[0] == "https://integrate.api.nvidia.com/v1/chat/completions"
        assert call.kwargs["json"]["model"] == "qwen/qwen4-35b-a3b"
        assert call.kwargs["json"]["max_tokens"] == 1
        assert call.kwargs["headers"]["Authorization"] == "Bearer nvapi-test"

    @patch("httpx.Client.post")
    def test_check_model_access_accepts_rate_limited_as_callable(self, mock_post):
        mock_post.return_value = _mock_response(429, text="rate limited")

        provider = OpenAIProvider(model="test-model", api_key="sk-test")
        ok, detail = provider.check_model_access()
        assert ok is True
        assert "rate-limited" in detail

    @patch("httpx.Client.post")
    def test_check_model_access_404_reports_model_not_callable(self, mock_post):
        mock_post.return_value = _mock_response(404, text="not found")

        provider = OpenAIProvider(model="nvidia/nemotron-3-ultra-550b-a55b", api_key="nvapi-test")
        ok, detail = provider.check_model_access()
        assert ok is False
        assert "HTTP 404" in detail
        assert "CLOUD_MODELS" in detail

    @patch.object(settings, "GROQ_API_KEY", "gsk-test")
    @patch("httpx.Client.post")
    def test_check_model_access_401_names_provider_env(self, mock_post):
        mock_post.return_value = _mock_response(401, text="invalid key")

        provider = OpenAIProvider(provider_name="groq", model="openai/gpt-oss-20b")
        ok, detail = provider.check_model_access()
        assert ok is False
        assert "HTTP 401" in detail
        assert "GROQ_API_KEY" in detail

    @patch("httpx.Client.post")
    def test_check_model_access_timeout_is_unreachable(self, mock_post):
        mock_post.side_effect = httpx.TimeoutException("timed out")
        provider = OpenAIProvider(model="test-model", api_key="sk-test")
        ok, detail = provider.check_model_access()
        assert ok is False
        assert "Timed out" in detail

    def test_check_model_access_without_key_does_not_call_network(self):
        provider = OpenAIProvider(model="test-model", api_key="")
        ok, detail = provider.check_model_access()
        assert ok is False
        assert "CLOUD_API_KEY" in detail

    # ── Discovery ──────────────────────────────────────────────

    @patch("httpx.Client.get")
    def test_openai_discover_models_uses_supplied_key(self, mock_get):
        mock_get.return_value = _mock_response(
            200,
            {
                "data": [
                    {"id": "z-ai/glm-5.3-flash", "owned_by": "z-ai", "created": 1},
                    {"id": "qwen/qwen4-35b-a3b", "owned_by": "qwen", "created": 2},
                ]
            },
        )

        provider = OpenAIProvider(model="unused", api_key="server-key")
        models = provider.discover_models("nvapi-user-key")

        assert [model["id"] for model in models] == [
            "qwen/qwen4-35b-a3b",
            "z-ai/glm-5.3-flash",
        ]
        assert mock_get.call_args.kwargs["headers"]["Authorization"] == (
            "Bearer nvapi-user-key"
        )
        assert mock_get.call_args.args[0] == "https://integrate.api.nvidia.com/v1/models"

    @patch.object(settings, "GROQ_BASE_URL", "https://api.groq.com/openai/v1")
    @patch("httpx.Client.get")
    def test_groq_discover_uses_groq_endpoint(self, mock_get):
        mock_get.return_value = _mock_response(
            200, {"data": [{"id": "openai/gpt-oss-20b", "owned_by": "openai"}]}
        )
        provider = OpenAIProvider(provider_name="groq", model="unused")
        models = provider.discover_models("gsk-user-key")
        assert [model["id"] for model in models] == ["openai/gpt-oss-20b"]
        assert mock_get.call_args.args[0] == "https://api.groq.com/openai/v1/models"

    @patch("httpx.Client.get")
    def test_openai_discover_models_rejects_bad_key(self, mock_get):
        mock_get.return_value = _mock_response(401, text="invalid key")

        provider = OpenAIProvider(model="unused", api_key="server-key")
        with pytest.raises(ProviderAuthenticationError):
            provider.discover_models("nvapi-bad-key")

    @patch("httpx.Client.post")
    def test_openai_verify_api_key_accepts(self, mock_post):
        mock_post.return_value = _mock_response(200, {"choices": []})

        provider = OpenAIProvider(model="unused", api_key="server-key")
        ok, detail = provider.verify_api_key(
            "nvapi-user-key",
            [
                "qwen/qwen4-35b-a3b",
                "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
            ],
        )

        assert ok is True
        assert "one-token" in detail
        call = mock_post.call_args
        assert call.kwargs["headers"]["Authorization"] == "Bearer nvapi-user-key"
        assert call.kwargs["json"]["max_tokens"] == 1
        # The lightweight model is preferred over a larger configured one.
        assert call.kwargs["json"]["model"] == "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"

    @patch("httpx.Client.post")
    def test_openai_verify_api_key_rejects_bad_key(self, mock_post):
        mock_post.return_value = _mock_response(403, text="Authorization failed")

        provider = OpenAIProvider(model="unused", api_key="server-key")
        with pytest.raises(ProviderAuthenticationError):
            provider.verify_api_key(
                "nvapi-bad-key",
                ["nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"],
            )

    @patch("httpx.Client.post")
    def test_openai_verify_api_key_reports_unknown_on_timeout(self, mock_post):
        mock_post.side_effect = httpx.TimeoutException("timed out")

        provider = OpenAIProvider(model="unused", api_key="server-key")
        ok, detail = provider.verify_api_key(
            "nvapi-user-key",
            ["nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"],
        )

        assert ok is False
        assert "did not answer" in detail

    @patch.object(settings, "CLOUD_ENABLED", False)
    @patch("httpx.Client.post")
    def test_openai_explicit_key_bypasses_server_cloud_switch(self, mock_post):
        mock_post.return_value = _mock_response(
            200,
            {
                "choices": [{"message": {"content": "BYOK answer"}}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 4},
            },
        )

        provider = OpenAIProvider(
            model="test-model", api_key="nvapi-user-key", byok=True
        )
        result = provider.generate("Hi")

        assert result.text == "BYOK answer"
        mock_post.assert_called_once()

    @patch.object(settings, "GROQ_ENABLED", False)
    @patch("httpx.Client.post")
    def test_groq_explicit_key_bypasses_server_switch(self, mock_post):
        mock_post.return_value = _mock_response(
            200,
            {
                "choices": [{"message": {"content": "Groq BYOK answer"}}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 4},
            },
        )

        provider = OpenAIProvider(
            provider_name="groq",
            model="openai/gpt-oss-20b",
            api_key="gsk-user-key",
            byok=True,
        )
        result = provider.generate("Hi")

        assert result.provider == "groq"
        assert result.text == "Groq BYOK answer"
        assert mock_post.call_args.kwargs["headers"]["Authorization"] == "Bearer gsk-user-key"
