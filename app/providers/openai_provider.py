"""
OpenAI-compatible Provider Adapter.

Connects to any endpoint that speaks the OpenAI /chat/completions protocol:
OpenAI, OpenRouter, Groq, DeepSeek, Together, Mistral, LM Studio, vLLM, or
another Ollama's /v1 surface. The endpoint and model are configured with
OPENAI_BASE_URL and OPENAI_MODEL in .env.

Like the rest of the cloud path, server-key generation is gated by
OPENAI_ENABLED: a key can exist while the account has no credit or the model
name is wrong, so automatic routing must not send traffic until the operator
explicitly enables cloud execution. A caller-supplied BYOK key is an explicit
per-request choice and may be used while the server-wide switch is off; it is
never stored.
"""

from __future__ import annotations

from typing import Any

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
        byok: bool = False,
    ):
        self._model = model or settings.OPENAI_MODEL
        self._api_key = api_key if api_key is not None else settings.OPENAI_API_KEY
        # A caller-supplied key (BYOK) is an explicit, per-request choice, so
        # it may generate even when the server's own cloud routing is disabled.
        self._byok = byok and bool(str(self._api_key).strip())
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

    @staticmethod
    def _headers_for(api_key: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {api_key.strip()}",
            "Content-Type": "application/json",
        }

    def _redact(self, text: str, extra_key: str | None = None) -> str:
        """Remove configured/caller-supplied keys from error text, if present."""
        keys = [(self._api_key or "").strip()]
        if extra_key:
            keys.append(extra_key.strip())
        for key in keys:
            if key:
                text = text.replace(key, "[redacted]")
        return text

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

    def discover_models(self, api_key: str | None = None) -> list[dict[str, Any]]:
        """
        List the models a caller-supplied key can see at this endpoint.

        This performs a read-only GET /models call. It never persists the key
        and never returns it to the caller. Raises ProviderAuthenticationError
        for rejected keys and ProviderUnavailable for transport/endpoint errors.

        Note: some providers (including NVIDIA's integrate.api.nvidia.com)
        expose the model catalog without authentication, so a successful
        listing does not prove the key is valid. Call verify_api_key() for a
        real authentication check.
        """
        key = (api_key if api_key is not None else self._api_key or "").strip()
        if not key:
            raise ProviderAuthenticationError(
                "A provider API key is required to list models.",
                provider=self.name,
            )

        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(
                    f"{self._base_url}/models", headers=self._headers_for(key)
                )
        except httpx.TimeoutException as exc:
            raise ProviderUnavailable(
                f"Model discovery timed out while contacting {self._base_url}.",
                provider=self.name,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailable(
                f"Cannot reach {self._base_url}: {self._redact(str(exc), key)}",
                provider=self.name,
            ) from exc

        if response.status_code in (401, 403):
            raise ProviderAuthenticationError(
                f"The provider rejected this API key (HTTP {response.status_code}). "
                "Check that the key is valid and active.",
                provider=self.name,
            )
        if response.status_code == 404:
            raise ProviderUnavailable(
                f"Endpoint {self._base_url} returned 404 for /models. "
                "Check OPENAI_BASE_URL.",
                provider=self.name,
            )
        if response.status_code >= 400:
            raise ProviderUnavailable(
                f"Model listing failed (HTTP {response.status_code}): "
                f"{self._redact(response.text[:200], key)}",
                provider=self.name,
            )

        try:
            payload = response.json()
            entries = payload.get("data", [])
        except (TypeError, ValueError, AttributeError) as exc:
            raise ProviderUnavailable(
                "Model listing returned an unreadable payload.",
                provider=self.name,
            ) from exc

        models: list[dict[str, Any]] = []
        seen: set[str] = set()
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            model_id = entry.get("id")
            if not isinstance(model_id, str) or not model_id.strip() or model_id in seen:
                continue
            seen.add(model_id)
            models.append(
                {
                    "id": model_id,
                    "owned_by": entry.get("owned_by"),
                    "created": entry.get("created"),
                }
            )
        models.sort(key=lambda item: item["id"])
        return models

    # Lightweight chat models are used only to confirm a key. They answer a
    # one-token request quickly and cheaply; embedding, safety, vision, and
    # code-completion endpoints are excluded because /chat/completions may not
    # accept them.
    _PROBE_HINTS = (
        "lightning",
        "nano",
        "mini",
        "flash",
        "small",
        "e4b",
        "a3b",
        "3b",
        "4b",
        "8b",
    )
    _PROBE_EXCLUDES = (
        "embed",
        "rerank",
        "retriev",
        "guard",
        "safety",
        "topic-control",
        "vlm",
        "vision",
        "parakeet",
        "whisper",
        "tts",
        "diffusion",
        "starcoder",
        "deplot",
        "kosmos",
        "fuyu",
        "neva",
        "clip",
    )

    @classmethod
    def _probe_candidates(cls, model_ids: list[str]) -> list[str]:
        """Pick up to two likely chat models for a cheap auth probe."""
        usable = [
            model_id
            for model_id in model_ids
            if model_id
            and not any(marker in model_id.lower() for marker in cls._PROBE_EXCLUDES)
        ]

        def rank(model_id: str) -> tuple[int, int, str]:
            lowered = model_id.lower()
            for index, hint in enumerate(cls._PROBE_HINTS):
                if hint in lowered:
                    return (index, len(model_id), model_id)
            return (len(cls._PROBE_HINTS), len(model_id), model_id)

        usable.sort(key=rank)
        return usable[:2]

    def verify_api_key(
        self,
        api_key: str,
        model_ids: list[str],
    ) -> tuple[bool, str]:
        """
        Confirm that a caller-supplied key is accepted by the provider.

        A one-token chat request is the only reliable check when the model
        catalog is public: providers return 401/403 for a bad key but still
        list their catalog anonymously. The key is used for this probe only
        and is never stored or echoed.

        Returns (verified, detail). Raises ProviderAuthenticationError when
        the provider explicitly rejects the key, and returns verified=False
        when the provider could not give a definitive answer (timeouts,
        outages) so the caller can decide how to report it.
        """
        key = (api_key or "").strip()
        if not key:
            raise ProviderAuthenticationError(
                "A provider API key is required.",
                provider=self.name,
            )

        candidates = self._probe_candidates(model_ids)
        if not candidates:
            return (
                False,
                "The provider listed no chat-capable model to verify the key against.",
            )

        last_error = "The provider did not confirm the key."
        for model_id in candidates:
            payload = {
                "model": model_id,
                "messages": [{"role": "user", "content": "ping"}],
                "temperature": 0,
                "max_tokens": 1,
                "stream": False,
            }
            try:
                with httpx.Client(timeout=8.0) as client:
                    response = client.post(
                        f"{self._base_url}/chat/completions",
                        json=payload,
                        headers=self._headers_for(key),
                    )
            except httpx.TimeoutException:
                last_error = (
                    f"The provider did not answer a key-verification request "
                    f"to '{model_id}' within 8 seconds."
                )
                continue
            except httpx.RequestError as exc:
                last_error = self._redact(
                    f"Cannot reach {self._base_url}: {exc}", key
                )
                continue

            if response.status_code in (401, 403):
                raise ProviderAuthenticationError(
                    f"The provider rejected this API key (HTTP "
                    f"{response.status_code}). Check that the key is valid and "
                    "active.",
                    provider=self.name,
                )
            if 200 <= response.status_code < 300:
                return (
                    True,
                    f"Key verified with a one-token test request to '{model_id}'.",
                )
            if response.status_code == 429:
                # Rate limiting happens after authentication, so the key
                # itself is valid even though the probe was throttled.
                return (
                    True,
                    "Key accepted; the provider rate-limited the one-token "
                    "verification request.",
                )
            if response.status_code == 404:
                # The candidate was de-listed or unavailable to this account;
                # try the next one instead of judging the key.
                last_error = (
                    f"Model '{model_id}' was not available for the key "
                    "verification request."
                )
                continue
            if response.status_code >= 500:
                last_error = (
                    f"Provider returned HTTP {response.status_code} during "
                    "key verification."
                )
                continue
            # 400/422 and similar mean the request reached the provider and
            # passed authentication; the key is valid even if our probe
            # payload was rejected.
            return (
                True,
                f"Key accepted (provider replied HTTP {response.status_code} "
                "to the verification request).",
            )

        return (False, last_error)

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

        if not settings.OPENAI_ENABLED and not self._byok:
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
                f"Authentication failed (HTTP {response.status_code}): "
                f"{self._redact(response.text[:300])}",
                provider=self.name,
            )
        if response.status_code == 429:
            raise ProviderRateLimited(
                f"Provider rate limit or quota exceeded: "
                f"{self._redact(response.text[:300])}",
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
                f"Provider returned HTTP {response.status_code}: "
                f"{self._redact(response.text[:300])}",
                provider=self.name,
            )
        if response.status_code >= 400:
            raise ProviderBadRequest(
                f"Provider rejected the request (HTTP {response.status_code}): "
                f"{self._redact(response.text[:300])}",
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
        # models (e.g. Nemotron on NVIDIA NIM) can spend the entire max_tokens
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
