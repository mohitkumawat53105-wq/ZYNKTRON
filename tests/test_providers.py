"""
Unit tests for Provider adapters and error normalization.
"""

from __future__ import annotations

import httpx
import pytest
from unittest.mock import MagicMock, patch

from app.providers import (
    FALLBACK_ELIGIBLE,
    FALLBACK_INELIGIBLE,
    OllamaProvider,
    OpenAIProvider,
    ProviderAuthenticationError,
    ProviderBadRequest,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
    get_provider,
)
from app.schemas import ProviderResponse


class TestOllamaProvider:
    """Test Ollama adapter and error handling."""

    def test_ollama_properties(self):
        provider = OllamaProvider(model="test-model", base_url="http://localhost:11434")
        assert provider.name == "ollama"
        assert provider.model_name == "test-model"

    @patch("httpx.Client.post")
    def test_ollama_generate_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": "Hello from mock Ollama",
            "prompt_eval_count": 10,
            "eval_count": 20,
        }
        mock_post.return_value = mock_response

        provider = OllamaProvider(model="test-model")
        res = provider.generate("Hi")

        assert isinstance(res, ProviderResponse)
        assert res.text == "Hello from mock Ollama"
        assert res.provider == "ollama"
        assert res.model == "test-model"
        assert res.input_tokens == 10
        assert res.output_tokens == 20

    @patch("httpx.Client.post")
    def test_ollama_connect_error(self, mock_post):
        mock_post.side_effect = httpx.ConnectError("Connection refused")
        provider = OllamaProvider(model="test-model")

        with pytest.raises(ProviderUnavailable) as exc_info:
            provider.generate("Hi")
        assert "Cannot connect" in str(exc_info.value)
        assert issubclass(ProviderUnavailable, FALLBACK_ELIGIBLE)

    @patch("httpx.Client.post")
    def test_ollama_timeout(self, mock_post):
        mock_post.side_effect = httpx.ReadTimeout("Timeout")
        provider = OllamaProvider(model="test-model")

        with pytest.raises(ProviderTimeout):
            provider.generate("Hi")
        assert issubclass(ProviderTimeout, FALLBACK_ELIGIBLE)

    @patch("httpx.Client.post")
    def test_ollama_404_model_not_found(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_post.return_value = mock_response

        provider = OllamaProvider(model="nonexistent")
        with pytest.raises(ProviderBadRequest):
            provider.generate("Hi")
        assert issubclass(ProviderBadRequest, FALLBACK_INELIGIBLE)

    @patch("httpx.Client.get")
    def test_ollama_is_available(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        provider = OllamaProvider(model="test-model")
        assert provider.is_available() is True

        mock_get.side_effect = Exception("error")
        assert provider.is_available() is False


class TestProviderFactory:
    """Test get_provider factory."""

    def test_get_ollama_provider(self):
        p = get_provider("ollama", "qwen3.5:4b")
        assert isinstance(p, OllamaProvider)
        assert p.model_name == "qwen3.5:4b"

    def test_get_openai_provider(self):
        p = get_provider("openai", "z-ai/glm-5.3-flash")
        assert isinstance(p, OpenAIProvider)
        assert p.model_name == "z-ai/glm-5.3-flash"

    def test_get_unknown_provider(self):
        with pytest.raises(ValueError):
            get_provider("bedrock")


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

    def test_openai_requires_key(self):
        provider = OpenAIProvider(model="test-model", api_key="")
        assert provider.is_available() is False
        with pytest.raises(ProviderAuthenticationError):
            provider.generate("Hi")

    @patch("app.providers.openai_provider.settings.OPENAI_ENABLED", True)
    @patch("httpx.Client.post")
    def test_openai_generate_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Hello from mock cloud"}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 11},
        }
        mock_post.return_value = mock_response

        provider = OpenAIProvider(model="test-model", api_key="sk-test")
        res = provider.generate("Hi")

        assert isinstance(res, ProviderResponse)
        assert res.text == "Hello from mock cloud"
        assert res.provider == "openai"
        assert res.model == "test-model"
        assert res.input_tokens == 7
        assert res.output_tokens == 11

    @patch("app.providers.openai_provider.settings.OPENAI_ENABLED", False)
    @patch("httpx.Client.post")
    def test_openai_disabled_is_never_called(self, mock_post):
        provider = OpenAIProvider(model="test-model", api_key="sk-test")
        with pytest.raises(ProviderUnavailable):
            provider.generate("Hi")
        mock_post.assert_not_called()

    @patch("app.providers.openai_provider.settings.OPENAI_ENABLED", True)
    @patch("httpx.Client.post")
    def test_openai_auth_error(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = "invalid api key"
        mock_post.return_value = mock_response

        provider = OpenAIProvider(model="test-model", api_key="sk-wrong")
        with pytest.raises(ProviderAuthenticationError):
            provider.generate("Hi")

    @patch("app.providers.openai_provider.settings.OPENAI_ENABLED", True)
    @patch("httpx.Client.post")
    def test_openai_unknown_model_is_bad_request(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_response.text = "model not found"
        mock_post.return_value = mock_response

        provider = OpenAIProvider(model="nope", api_key="sk-test")
        with pytest.raises(ProviderBadRequest):
            provider.generate("Hi")

    @patch("httpx.Client.get")
    def test_openai_check_model_access_success(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": [{"id": "test-model"}]}
        mock_get.return_value = mock_response

        provider = OpenAIProvider(model="test-model", api_key="sk-test")
        ok, detail = provider.check_model_access()
        assert ok is True
        assert "test-model" in detail

    @patch("httpx.Client.get")
    def test_openai_discover_models_uses_supplied_key(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "data": [
                {"id": "z-ai/glm-5.3-flash", "owned_by": "z-ai", "created": 1},
                {"id": "nvidia/nemotron-3-ultra-550b-a55b", "owned_by": "nvidia", "created": 2},
            ]
        }
        mock_get.return_value = mock_response

        provider = OpenAIProvider(model="unused", api_key="server-key")
        models = provider.discover_models("nvapi-user-key")

        assert [model["id"] for model in models] == [
            "nvidia/nemotron-3-ultra-550b-a55b",
            "z-ai/glm-5.3-flash",
        ]
        assert mock_get.call_args.kwargs["headers"]["Authorization"] == (
            "Bearer nvapi-user-key"
        )

    @patch("httpx.Client.get")
    def test_openai_discover_models_rejects_bad_key(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.text = "invalid key"
        mock_get.return_value = mock_response

        provider = OpenAIProvider(model="unused", api_key="server-key")
        with pytest.raises(ProviderAuthenticationError):
            provider.discover_models("nvapi-bad-key")

    @patch("httpx.Client.post")
    def test_openai_verify_api_key_accepts(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"choices": []}
        mock_post.return_value = mock_response

        provider = OpenAIProvider(model="unused", api_key="server-key")
        ok, detail = provider.verify_api_key(
            "nvapi-user-key",
            [
                "z-ai/glm-5.3-flash",
                "nvidia/nemotron-3.5-lightning-30b-a3b",
            ],
        )

        assert ok is True
        assert "one-token" in detail
        call = mock_post.call_args
        assert call.kwargs["headers"]["Authorization"] == "Bearer nvapi-user-key"
        assert call.kwargs["json"]["max_tokens"] == 1
        # The lightweight model is preferred over a larger configured one.
        assert call.kwargs["json"]["model"] == "nvidia/nemotron-3.5-lightning-30b-a3b"

    @patch("httpx.Client.post")
    def test_openai_verify_api_key_rejects_bad_key(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 403
        mock_response.text = "Authorization failed"
        mock_post.return_value = mock_response

        provider = OpenAIProvider(model="unused", api_key="server-key")
        with pytest.raises(ProviderAuthenticationError):
            provider.verify_api_key(
                "nvapi-bad-key",
                ["nvidia/nemotron-3.5-lightning-30b-a3b"],
            )

    @patch("httpx.Client.post")
    def test_openai_verify_api_key_reports_unknown_on_timeout(self, mock_post):
        mock_post.side_effect = httpx.TimeoutException("timed out")

        provider = OpenAIProvider(model="unused", api_key="server-key")
        ok, detail = provider.verify_api_key(
            "nvapi-user-key",
            ["nvidia/nemotron-3.5-lightning-30b-a3b"],
        )

        assert ok is False
        assert "did not answer" in detail

    @patch("app.providers.openai_provider.settings.OPENAI_ENABLED", False)
    @patch("httpx.Client.post")
    def test_openai_explicit_key_bypasses_server_cloud_switch(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "BYOK answer"}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 4},
        }
        mock_post.return_value = mock_response

        provider = OpenAIProvider(
            model="test-model", api_key="nvapi-user-key", byok=True
        )
        result = provider.generate("Hi")

        assert result.text == "BYOK answer"
        mock_post.assert_called_once()
