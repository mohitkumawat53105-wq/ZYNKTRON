"""
Providers package — provider factory and registry.

MavRoutiq supports two provider contracts:
  - ollama: local inference over the Ollama HTTP API
  - openai: any OpenAI-compatible /chat/completions endpoint (NVIDIA NIM,
    OpenAI, OpenRouter, Groq, Together, vLLM, LM Studio, ...)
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
from app.providers.ollama_provider import OllamaProvider
from app.providers.openai_provider import OpenAIProvider


def get_provider(
    provider_name: str,
    model_name: str | None = None,
    *,
    api_key: str | None = None,
) -> BaseProvider:
    """
    Factory to retrieve a provider instance by name.

    ``api_key`` is an optional per-request BYOK credential. It is currently
    meaningful only for the OpenAI-compatible adapter; local Ollama ignores it.
    """
    provider_name = provider_name.strip().lower()
    if provider_name == "ollama":
        return OllamaProvider(model=model_name)
    if provider_name == "openai":
        return OpenAIProvider(model=model_name, api_key=api_key, byok=api_key is not None)
    raise ValueError(
        f"Unknown provider: '{provider_name}'. Supported: 'ollama', 'openai'."
    )


__all__ = [
    "BaseProvider",
    "OllamaProvider",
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
