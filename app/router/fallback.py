"""
Bounded Fallback Manager.

Executes requests against the primary target and automatically retries
against a configured fallback provider ONLY when the failure is eligible
(infrastructure down, timeout, rate limit). Does not retry user errors
or auth failures. Prevents retry loops (bounded to 1 fallback attempt).
"""

from __future__ import annotations

import time
from typing import NamedTuple

from app.config import settings
from app.providers import (
    FALLBACK_ELIGIBLE,
    FALLBACK_INELIGIBLE,
    get_provider,
)
from app.router.routing_engine import Target
from app.schemas import ProviderResponse, RequestStatus


class ExecutionOutcome(NamedTuple):
    response: ProviderResponse | None
    latency_ms: float
    fallback_used: bool
    final_provider: str
    final_model: str
    status: RequestStatus
    error_message: str | None = None
    error_type: str | None = None
    escalation_used: bool = False  # quality-gate retry on a stronger target


class FallbackManager:
    """Orchestrates resilient generation with bounded fallback."""

    @staticmethod
    def execute(
        primary: Target,
        fallback: Target | None,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        top_p: float = 0.9,
        allow_fallback: bool = True,
        provider_api_key: str | None = None,
        byok_provider: str | None = None,
    ) -> ExecutionOutcome:
        """
        Execute request with bounded fallback.

        ``provider_api_key`` is an optional per-request BYOK credential for
        ``byok_provider`` (defaults to the primary provider id ``"openai"``).
        It is forwarded ONLY to targets belonging to that provider and is
        never logged or persisted. Targets on other providers use the server's
        configured credential.
        """
        start_time = time.perf_counter()
        token_budget = max_tokens if max_tokens is not None else settings.DEFAULT_MAX_TOKENS
        key_provider = (
            settings.normalize_provider(byok_provider or "openai")
            if provider_api_key
            else None
        )

        def build(provider_name: str, model_name: str):
            if provider_api_key and provider_name == key_provider:
                return get_provider(provider_name, model_name, api_key=provider_api_key)
            return get_provider(provider_name, model_name)

        # 1. Attempt Primary Target
        primary_provider = build(primary.provider, primary.model)
        primary_error: Exception | None = None

        try:
            res = primary_provider.generate(
                prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=token_budget,
                top_p=top_p,
            )
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            return ExecutionOutcome(
                response=res,
                latency_ms=round(elapsed_ms, 2),
                fallback_used=False,
                final_provider=primary.provider,
                final_model=primary.model,
                status=RequestStatus.SUCCESS,
            )
        except FALLBACK_INELIGIBLE as exc:
            # Bad prompt or bad credentials — NEVER retry
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return ExecutionOutcome(
                response=None,
                latency_ms=round(elapsed_ms, 2),
                fallback_used=False,
                final_provider=primary.provider,
                final_model=primary.model,
                status=RequestStatus.FAILURE,
                error_message=str(exc),
                error_type=type(exc).__name__,
            )
        except FALLBACK_ELIGIBLE as exc:
            primary_error = exc
        except Exception as exc:
            # Unknown general error — treat as eligible for one fallback attempt
            primary_error = exc

        # 2. Check if Fallback should be triggered
        can_fallback = (
            allow_fallback
            and fallback is not None
            and (fallback.provider != primary.provider or fallback.model != primary.model)
        )

        if not can_fallback:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return ExecutionOutcome(
                response=None,
                latency_ms=round(elapsed_ms, 2),
                fallback_used=False,
                final_provider=primary.provider,
                final_model=primary.model,
                status=RequestStatus.FAILURE,
                error_message=str(primary_error),
                error_type=type(primary_error).__name__,
            )

        # 3. Attempt Fallback Target (Bounded: strictly 1 retry)
        try:
            fallback_provider = build(fallback.provider, fallback.model)
            res = fallback_provider.generate(
                prompt,
                system_prompt=system_prompt,
                temperature=temperature,
                max_tokens=token_budget,
                top_p=top_p,
            )
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            return ExecutionOutcome(
                response=res,
                latency_ms=round(elapsed_ms, 2),
                fallback_used=True,
                final_provider=fallback.provider,
                final_model=fallback.model,
                status=RequestStatus.SUCCESS,
                error_type=type(primary_error).__name__,  # Record what triggered fallback
            )
        except Exception as fallback_exc:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            combined_error = (
                f"Primary ({primary.provider}:{primary.model}) failed: {primary_error}; "
                f"Fallback ({fallback.provider}:{fallback.model}) failed: {fallback_exc}"
            )
            return ExecutionOutcome(
                response=None,
                latency_ms=round(elapsed_ms, 2),
                fallback_used=True,
                final_provider=fallback.provider,
                final_model=fallback.model,
                status=RequestStatus.FAILURE,
                error_message=combined_error,
                error_type=type(fallback_exc).__name__,
            )
