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
    GeminiProvider,
    OllamaProvider,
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


class TestGeminiProvider:
    """Test Gemini adapter and error handling."""

    def test_gemini_is_available_without_key(self):
        provider = GeminiProvider(api_key="", model="gemini-test")
        assert provider.is_available() is False

    def test_gemini_generate_raises_auth_error_when_no_key(self):
        provider = GeminiProvider(api_key="", model="gemini-test")
        with pytest.raises(ProviderAuthenticationError):
            provider.generate("Hi")

    def test_gemini_is_available_with_key(self):
        provider = GeminiProvider(api_key="valid-key", model="gemini-test")
        assert provider.is_available() is True

    @patch("app.providers.gemini_provider.settings.GEMINI_ENABLED", True)
    @patch("app.providers.gemini_provider.GeminiProvider._get_client")
    def test_gemini_generate_success(self, mock_get_client):
        mock_client = MagicMock()
        mock_res = MagicMock()
        mock_res.text = "Hello from mock Gemini"
        mock_res.usage_metadata.prompt_token_count = 5
        mock_res.usage_metadata.candidates_token_count = 15
        mock_client.models.generate_content.return_value = mock_res
        mock_get_client.return_value = mock_client

        provider = GeminiProvider(api_key="test-key", model="gemini-test")
        res = provider.generate("Hello")

        assert isinstance(res, ProviderResponse)
        assert res.text == "Hello from mock Gemini"
        assert res.provider == "gemini"
        assert res.input_tokens == 5
        assert res.output_tokens == 15

    @patch("app.providers.gemini_provider.settings.GEMINI_ENABLED", True)
    @patch("app.providers.gemini_provider.GeminiProvider._get_client")
    def test_gemini_rate_limit_error(self, mock_get_client):
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = Exception("429 Resource exhausted: quota exceeded")
        mock_get_client.return_value = mock_client

        provider = GeminiProvider(api_key="test-key", model="gemini-test")
        with pytest.raises(ProviderRateLimited):
            provider.generate("Hello")
        assert issubclass(ProviderRateLimited, FALLBACK_ELIGIBLE)


class TestProviderFactory:
    """Test get_provider factory."""

    def test_get_ollama_provider(self):
        p = get_provider("ollama", "qwen3.5:4b")
        assert isinstance(p, OllamaProvider)
        assert p.model_name == "qwen3.5:4b"

    def test_get_gemini_provider(self):
        p = get_provider("gemini", "gemini-2.0-flash")
        assert isinstance(p, GeminiProvider)
        assert p.model_name == "gemini-2.0-flash"

    def test_get_unknown_provider(self):
        with pytest.raises(ValueError):
            get_provider("openai")
