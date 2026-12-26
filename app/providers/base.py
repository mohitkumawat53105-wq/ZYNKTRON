"""
Base provider interface and custom exceptions.

Every LLM provider adapter (OpenAI-compatible cloud endpoints) must inherit
from BaseProvider and implement generate() and is_available().

The exception hierarchy defines which failures are eligible for
automatic fallback and which are not.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas import ProviderResponse


# ── Custom Exceptions ───────────────────────────────────────


class ProviderError(Exception):
    """Base exception for all provider errors."""

    def __init__(self, message: str, provider: str = "unknown"):
        self.provider = provider
        super().__init__(message)


# --- Fallback-ELIGIBLE errors (transient / infrastructure) ---

class ProviderUnavailable(ProviderError):
    """Provider service is down or unreachable."""
    pass


class ProviderTimeout(ProviderError):
    """Request exceeded the configured timeout."""
    pass


class ProviderRateLimited(ProviderError):
    """Provider returned 429 or quota exhausted."""
    pass


# --- Fallback-INELIGIBLE errors (user/config problems) ---

class ProviderAuthenticationError(ProviderError):
    """API key is invalid or missing (401/403)."""
    pass


class ProviderBadRequest(ProviderError):
    """The request itself is invalid (400)."""
    pass


# Convenience sets for the fallback manager
FALLBACK_ELIGIBLE = (ProviderUnavailable, ProviderTimeout, ProviderRateLimited)
FALLBACK_INELIGIBLE = (ProviderAuthenticationError, ProviderBadRequest)


# ── Base Provider ───────────────────────────────────────────


class BaseProvider(ABC):
    """
    Abstract base class for LLM provider adapters.

    Every provider must:
    1. Accept a prompt and return a ProviderResponse.
    2. Report whether the provider is currently reachable.
    3. Raise only the exceptions defined above (never raw HTTP errors).
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier, e.g. 'openai' or 'groq'."""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Model tag currently configured, e.g. 'qwen/qwen4-35b-a3b'."""
        ...

    @abstractmethod
    def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 512,
        top_p: float = 0.9,
    ) -> ProviderResponse:
        """
        Generate a response from the LLM.

        Args:
            prompt: The user's message.
            system_prompt: Optional system instruction.
            temperature: Sampling temperature (0.0–2.0).
            max_tokens: Maximum tokens in the response.
            top_p: Nucleus sampling probability mass.

        Returns:
            ProviderResponse with text, provider name, model name,
            and optional token counts.

        Raises:
            ProviderUnavailable: Service unreachable.
            ProviderTimeout: Request timed out.
            ProviderRateLimited: Quota/rate limit hit.
            ProviderAuthenticationError: Bad or missing credentials.
            ProviderBadRequest: Invalid request parameters.
        """
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """
        Quick health check — can the provider accept requests right now?

        Should be non-blocking and fast (e.g. a lightweight HTTP ping).
        Return False rather than raising on failure.
        """
        ...

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name!r}, model={self.model_name!r})"
