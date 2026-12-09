"""
OpenAI-compatible Provider Adapter.

Connects to any endpoint that speaks the OpenAI /chat/completions protocol:
OpenAI, OpenRouter, Groq, DeepSeek, Together, Mistral, LM Studio, vLLM, or
another Ollama's /v1 surface. The endpoint and model are configured with
OPENAI_BASE_URL and OPENAI_MODEL in .env.

Like the rest of the cloud path, generation is gated by OPENAI_ENABLED: a key can exist while the
account has no credit or the model name is wrong, so automatic routing must
not send traffic until the operator explicitly enables cloud execution.
"""

from __future__ import annotations

import httpx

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


class OpenAIProvider(BaseProvider):
    """Adapter for OpenAI-compatible chat completion APIs."""

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float | None = None,
    ):
        self._model = model or settings.OPENAI_MODEL
        self._api_key = api_key if api_key is not None else settings.OPENAI_API_KEY
        self._base_url = (base_url or settings.OPENAI_BASE_URL).rstrip("/")
        self._timeout = timeout if timeout is not None else float(settings.REQUEST_TIMEOUT_SECONDS)

    @property
    def name(self) -> str:
        return "openai"

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def enabled(self) -> bool:
        return settings.OPENAI_ENABLED

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key.strip()}",
            "Content-Type": "application/json",
        }

    def is_available(self) -> bool:
        """Returns True only if an API key is present."""
        return bool(self._api_key and self._api_key.strip())

    def check_model_access(self) -> tuple[bool, str]:
        """
        Verify the key and model name without consuming generation quota.

        GET /models is cheap on every OpenAI-compatible provider and catches
        invalid keys, wrong base URLs, and unknown model tags. A successful
        listing does not prove the account has credit, so callers must keep
        generation opt-in regardless of this result.
        """
        if not self.is_available():
            return False, "OpenAI-compatible API key is not configured."
        try:
            with httpx.Client(timeout=5.0) as client:
                res = client.get(f"{self._base_url}/models", headers=self._headers)
        except httpx.HTTPError as exc:
            return False, f"Cannot reach {self._base_url}: {exc}"
        if res.status_code in (401, 403):
            return False, f"Authentication failed (HTTP {res.status_code}). Check OPENAI_API_KEY."
        if res.status_code == 404:
            return False, (
                f"Endpoint {self._base_url} returned 404 for /models. "
                "Check OPENAI_BASE_URL."
            )
        if res.status_code >= 400:
            return False, f"Model listing failed (HTTP {res.status_code}): {res.text[:200]}"
        try:
            data = res.json()
            ids = {m.get("id") for m in data.get("data", []) if isinstance(m, dict)}
        except Exception:
            return False, "Model listing returned an unreadable payload."
        if not ids:
            return True, f"Key accepted by {self._base_url}; provider exposes no model list."
        if self._model in ids:
            return True, f"Model '{self._model}' listed by {self._base_url}."
        return False, (
            f"Key accepted, but model '{self._model}' is not offered here. "
            "Check OPENAI_MODEL."
        )

    def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 512,
        top_p: float = 0.9,
    ) -> ProviderResponse:
        """Execute prompt generation via POST {base_url}/chat/completions."""
        if not self.is_available():
            raise ProviderAuthenticationError(
                "OpenAI-compatible API key is not configured. Set OPENAI_API_KEY in .env.",
                provider=self.name,
            )

        if not settings.OPENAI_ENABLED:
            raise ProviderUnavailable(
                "OpenAI-compatible cloud routing is disabled. Set OPENAI_ENABLED=true "
                "after verifying the key, model, and account credit.",
                provider=self.name,
            )

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "top_p": top_p,
            "stream": False,
        }

        url = f"{self._base_url}/chat/completions"

        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(url, json=payload, headers=self._headers)
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(
                f"Request to {self._base_url} timed out after {self._timeout}s.",
                provider=self.name,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailable(
                f"Cannot connect to {self._base_url}: {exc}",
                provider=self.name,
            ) from exc

        if response.status_code in (401, 403):
            raise ProviderAuthenticationError(
                f"Authentication failed (HTTP {response.status_code}): {response.text[:300]}",
                provider=self.name,
            )
        if response.status_code == 429:
            raise ProviderRateLimited(
                f"Provider rate limit or quota exceeded: {response.text[:300]}",
                provider=self.name,
            )
        if response.status_code == 404:
            raise ProviderBadRequest(
                f"Model '{self._model}' not found at {self._base_url} (HTTP 404). "
                "Check OPENAI_MODEL.",
                provider=self.name,
            )
        if response.status_code >= 500:
            raise ProviderUnavailable(
                f"Provider returned HTTP {response.status_code}: {response.text[:300]}",
                provider=self.name,
            )
        if response.status_code >= 400:
            raise ProviderBadRequest(
                f"Provider rejected the request (HTTP {response.status_code}): {response.text[:300]}",
                provider=self.name,
            )

        try:
            data = response.json()
            choice = data["choices"][0]
            text = choice["message"]["content"] or ""
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderUnavailable(
                f"Unexpected response shape from {self._base_url}: {exc}",
                provider=self.name,
            ) from exc

        # An empty answer is a failed generation, not a success. Reasoning
        # models (e.g. GLM on NVIDIA NIM) can spend the entire max_tokens
        # budget on reasoning_content and return finish_reason="length" with
        # no answer text — reporting that as success would hand the user an
        # empty answer and inflate quality metrics. ProviderUnavailable is
        # fallback-eligible, so the same request gets one try on a target
        # that can answer within the budget.
        if not text.strip():
            finish_reason = choice.get("finish_reason") or "unknown"
            if finish_reason == "length":
                raise ProviderUnavailable(
                    f"Model '{self._model}' produced no answer text: the "
                    f"max_tokens={max_tokens} budget was exhausted during "
                    "reasoning (finish_reason=length). Increase max_tokens "
                    "or route to a non-reasoning model.",
                    provider=self.name,
                )
            raise ProviderUnavailable(
                f"Model '{self._model}' returned an empty answer "
                f"(finish_reason={finish_reason}).",
                provider=self.name,
            )

        usage = data.get("usage") or {}
        return ProviderResponse(
            text=text,
            provider=self.name,
            model=self._model,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
        )
