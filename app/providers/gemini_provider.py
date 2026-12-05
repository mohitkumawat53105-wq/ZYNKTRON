"""
Gemini API Provider Adapter.

Uses the official google-genai SDK for cloud inference.
Optional provider: if GEMINI_API_KEY is not set or empty,
is_available() returns False and generate() raises ProviderAuthenticationError.

Cloud generation is also gated by GEMINI_ENABLED. A key can exist while the
Google project has no usable quota (for example a 403 "free tier not
available" response), so automatic routing must not send traffic to it until
the operator explicitly enables cloud execution.
"""

from __future__ import annotations

from app.config import settings
from app.providers.base import (
    BaseProvider,
    ProviderAuthenticationError,
    ProviderBadRequest,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.schemas import ProviderResponse


class GeminiProvider(BaseProvider):
    """Adapter for Google Gemini API."""

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
    ):
        self._model = model or settings.GEMINI_MODEL
        self._api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self._timeout = timeout if timeout is not None else float(settings.REQUEST_TIMEOUT_SECONDS)
        self._client = None

    @property
    def name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def enabled(self) -> bool:
        return settings.GEMINI_ENABLED

    def _get_client(self):
        """Lazy initialization of the GenAI client."""
        if not self._api_key or not self._api_key.strip():
            raise ProviderAuthenticationError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in .env.",
                provider=self.name,
            )
        if self._client is None:
            try:
                from google import genai
                self._client = genai.Client(api_key=self._api_key.strip())
            except Exception as exc:
                raise ProviderUnavailable(
                    f"Failed to initialize Gemini client: {exc}",
                    provider=self.name,
                ) from exc
        return self._client

    def is_available(self) -> bool:
        """Returns True only if an API key is present."""
        return bool(self._api_key and self._api_key.strip())

    def check_model_access(self) -> tuple[bool, str]:
        """
        Verify the key and model metadata without consuming generation quota.

        A successful metadata lookup does not prove that generation is allowed
        on the project's billing plan, but it does catch invalid keys and
        unknown model names cheaply.
        """
        if not self.is_available():
            return False, "Gemini API key is not configured."
        try:
            client = self._get_client()
            model = client.models.get(model=self._model)
            display_name = getattr(model, "display_name", None) or self._model
            return True, f"Model metadata reachable: {display_name}"
        except Exception as exc:
            return False, str(exc)[:300]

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
        Generate response using Gemini API.
        """
        if not self.is_available():
            raise ProviderAuthenticationError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in .env.",
                provider=self.name,
            )

        if not settings.GEMINI_ENABLED:
            raise ProviderUnavailable(
                "Gemini cloud routing is disabled. Set GEMINI_ENABLED=true "
                "after verifying API billing/quota.",
                provider=self.name,
            )

        client = self._get_client()

        try:
            from google.genai import types

            config = types.GenerateContentConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
                top_p=top_p,
            )
            if system_prompt:
                config.system_instruction = system_prompt

            response = client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=config,
            )
        except ProviderAuthenticationError:
            raise
        except Exception as exc:
            error_msg = str(exc).lower()
            if "quota" in error_msg or "rate" in error_msg or "429" in error_msg:
                raise ProviderRateLimited(
                    f"Gemini quota or rate limit exceeded: {exc}",
                    provider=self.name,
                ) from exc
            elif "api_key" in error_msg or "unauthorized" in error_msg or "401" in error_msg or "403" in error_msg:
                raise ProviderAuthenticationError(
                    f"Gemini authentication failed: {exc}",
                    provider=self.name,
                ) from exc
            elif "timeout" in error_msg or "deadline" in error_msg:
                raise ProviderTimeout(
                    f"Gemini API request timed out: {exc}",
                    provider=self.name,
                ) from exc
            elif "invalid argument" in error_msg or "400" in error_msg:
                raise ProviderBadRequest(
                    f"Gemini invalid argument: {exc}",
                    provider=self.name,
                ) from exc
            else:
                raise ProviderUnavailable(
                    f"Gemini API error: {exc}",
                    provider=self.name,
                ) from exc

        # Extract tokens if present in metadata
        input_tokens = None
        output_tokens = None
        if hasattr(response, "usage_metadata") and response.usage_metadata:
            input_tokens = getattr(response.usage_metadata, "prompt_token_count", None)
            output_tokens = getattr(response.usage_metadata, "candidates_token_count", None)

        # Empty answer = failed generation (e.g. MAX_TOKENS hit before any
        # candidate text), never a silent success.
        answer_text = response.text or ""
        if not answer_text.strip():
            raise ProviderUnavailable(
                f"Gemini model '{self._model}' returned an empty answer. "
                "Increase max_tokens or check for a MAX_TOKENS finish reason.",
                provider=self.name,
            )

        return ProviderResponse(
            text=answer_text,
            provider=self.name,
            model=self._model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
