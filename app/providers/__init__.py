"""
Providers package — provider factory and registry.
"""

from __future__ import annotations

from app.config import settings
from app.providers.base import (
    BaseProvider,
    FALLBACK_ELIGIBLE,
    FALLBACK_INELIGIBLE,
    ProviderAuthenticationError,
    ProviderBadRequest,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.providers.gemini_provider import GeminiProvider
from app.providers.ollama_provider import OllamaProvider
from app.providers.openai_provider import OpenAIProvider


def get_provider(provider_name: str, model_name: str | None = None) -> BaseProvider:
    """
    Factory to retrieve a provider instance by name.
    """
    provider_name = provider_name.strip().lower()
    if provider_name == "ollama":
        return OllamaProvider(model=model_name)
    elif provider_name == "gemini":
        return GeminiProvider(model=model_name)
    elif provider_name == "openai":
        return OpenAIProvider(model=model_name)
    else:
        raise ValueError(
            f"Unknown provider: '{provider_name}'. Supported: 'ollama', 'gemini', 'openai'."
        )


__all__ = [
    "BaseProvider",
    "OllamaProvider",
    "GeminiProvider",
    "OpenAIProvider",
    "get_provider",
    "ProviderError",
    "ProviderUnavailable",
    "ProviderTimeout",
    "ProviderRateLimited",
    "ProviderAuthenticationError",
    "ProviderBadRequest",
    "FALLBACK_ELIGIBLE",
    "FALLBACK_INELIGIBLE",
]
