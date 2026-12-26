"""
Providers package — provider factory and registry.

ZYNKTRON routes to cloud providers that speak the OpenAI-compatible
/chat/completions protocol:

  - openai: primary endpoint (NVIDIA NIM by default; OpenAI, OpenRouter,
    DeepSeek, Together, or any compatible server)
  - groq:   Groq's OpenAI-compatible endpoint for cross-provider fallback

Both share the same OpenAIProvider adapter and are configured separately in
the environment (CLOUD_* vs GROQ_*).
"""

from __future__ import annotations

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
from app.providers.openai_provider import OpenAIProvider
from app.config import settings


def get_provider(
    provider_name: str,
    model_name: str | None = None,
    *,
    api_key: str | None = None,
) -> BaseProvider:
    """
    Factory to retrieve a provider instance by name.

    ``api_key`` is an optional per-request BYOK credential for the selected
    provider. Server credentials and endpoints are resolved per provider.
    """
    normalized = (provider_name or "").strip().lower()
    if normalized not in settings.provider_names:
        supported = ", ".join(repr(name) for name in settings.provider_names)
        raise ValueError(
            f"Unknown provider: '{provider_name}'. Supported: {supported}."
        )
    return OpenAIProvider(
        provider_name=normalized,
        model=model_name,
        api_key=api_key,
        byok=api_key is not None,
    )


__all__ = [
    "BaseProvider",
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
