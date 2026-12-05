"""
Ollama Provider Adapter.

Connects to a local or remote Ollama instance via its HTTP REST API.
Handles normalization of requests, responses, and errors.

The default request is deliberately constrained for a 4 GB laptop GPU:
a small context window, thinking disabled by default, and a bounded output
budget. Without these options Ollama may allocate a 262k context and spend
most of its time on CPU.
"""

from __future__ import annotations

import httpx

from app.config import settings
from app.providers.base import (
    BaseProvider,
    ProviderBadRequest,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)
from app.schemas import ProviderResponse


class OllamaProvider(BaseProvider):
    """Adapter for local inference via Ollama."""

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float | None = None,
    ):
        self._model = model or settings.OLLAMA_MODEL
        self._base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self._timeout = timeout if timeout is not None else float(settings.REQUEST_TIMEOUT_SECONDS)

    @property
    def name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def base_url(self) -> str:
        return self._base_url

    def list_models(self) -> list[str] | None:
        """Return installed model tags, or None when the server is unreachable."""
        try:
            with httpx.Client(timeout=3.0) as client:
                res = client.get(f"{self._base_url}/api/tags")
                if res.status_code != 200:
                    return None
                data = res.json()
                return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        except Exception:
            return None

    def is_available(self) -> bool:
        """Ping the Ollama tags endpoint with a short timeout."""
        return self.list_models() is not None

    def is_model_available(self, model: str | None = None) -> bool:
        """Check both the Ollama server and the configured model tag."""
        tags = self.list_models()
        if tags is None:
            return False
        target = model or self._model
        return target in tags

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
        Execute prompt generation via Ollama /api/generate.
        """
        payload = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
            "think": settings.OLLAMA_THINK,
            "keep_alive": settings.OLLAMA_KEEP_ALIVE,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                "num_ctx": settings.OLLAMA_NUM_CTX,
                "top_p": top_p,
            },
        }
        if system_prompt:
            payload["system"] = system_prompt

        url = f"{self._base_url}/api/generate"

        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(url, json=payload)
        except httpx.ConnectError as exc:
            raise ProviderUnavailable(
                f"Cannot connect to Ollama at {self._base_url}. Ensure Ollama is running.",
                provider=self.name,
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(
                f"Ollama request timed out after {self._timeout}s.",
                provider=self.name,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailable(
                f"Ollama network error: {exc}",
                provider=self.name,
            ) from exc

        if response.status_code == 404:
            raise ProviderBadRequest(
                f"Model '{self._model}' not found in Ollama. Pull it first with 'ollama pull {self._model}'.",
                provider=self.name,
            )
        if response.status_code == 429:
            raise ProviderRateLimited(
                "Ollama is currently rate limited or overloaded.",
                provider=self.name,
            )
        if response.status_code >= 500:
            raise ProviderUnavailable(
                f"Ollama returned HTTP {response.status_code}: {response.text[:300]}",
                provider=self.name,
            )
        if response.status_code >= 400:
            raise ProviderBadRequest(
                f"Ollama returned HTTP {response.status_code}: {response.text[:300]}",
                provider=self.name,
            )

        data = response.json()
        generated_text = data.get("response", "")
        # For thinking/reasoning models, if response is empty but thinking was produced:
        if not generated_text and data.get("thinking"):
            generated_text = data.get("thinking")

        # Empty answer = failed generation (e.g. token budget exhausted with
        # done_reason="length"), never a silent success.
        if not str(generated_text).strip():
            done_reason = data.get("done_reason") or "unknown"
            raise ProviderUnavailable(
                f"Ollama model '{self._model}' returned an empty answer "
                f"(done_reason={done_reason}). Increase max_tokens or check "
                "the model's thinking budget.",
                provider=self.name,
            )

        prompt_eval_count = data.get("prompt_eval_count")
        eval_count = data.get("eval_count")

        return ProviderResponse(
            text=generated_text,
            provider=self.name,
            model=self._model,
            input_tokens=prompt_eval_count,
            output_tokens=eval_count,
        )
